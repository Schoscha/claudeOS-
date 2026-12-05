#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AgentsOS v3 — Echte Agenten-Engine (Tool-Calling + 3 echte CLI-Agenten + Live Stage Bus)

Zuweisung der 3 echten Agenten (live verifiziert auf VPS sascha-kruss-1):
- claude      -> OpenCode CLI (/usr/bin/opencode run)      [Claude-Abo-Limit bis 6.12. 20:00, danach optional claude]
- gpee        -> Codex CLI    (/root/.local/bin/fcc-codex) [OpenAI Codex + echte PERSONA.md]
- antigravity -> Agy CLI      (/root/.local/bin/fcc-agy)   [Antigravity CLI + Verbund-Orchestrierung]

Architektur (inspiriert von fullstack-agent: backtalk + ai-visualizer + barehands):
1. Live Stage Bus (SSE): Server pusht Denken, Werkzeuge, CLI-Status und Live-Bühnenbefehle (<100ms).
2. Schnellspur (mode="tool", ~1–3s): Natives OpenAI Function Calling (FreeLLMAPI :3456) mit 8 echten Werkzeugen
   inkl. `draw_excalidraw` (auch freedraw/line/Herz), `clear_excalidraw`, `switch_partner`, `open_right_stage`,
   `read_doc`, `add_decision_card`, `get_system_status` und `run_real_cli_agent`.
3. Direkt-CLI-Spur (mode="cli"): Schickt Aufträge direkt an den jeweiligen echten CLI-Agenten mit vollem
   Projekt-, MEMORY.md-, v3-Plan- und Live-Bühnen-Zugriff (POST /api/stage/cmd).
"""

from __future__ import annotations

import base64
import json
import math
import os
import queue
import re
import subprocess
import threading
import time
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

ASSIGNED_AGENTS: dict[str, dict[str, str]] = {
    "claude": {
        "cli_id": "opencode",
        "label": "OpenCode CLI (VPS)",
        "short": "OpenCode",
        "fast_model": "auto",
        "role": "Coding-, Analyse- & System-Agent (läuft über OpenCode CLI; Claude-Abo resettet 6.12. 20:00)",
    },
    "gpee": {
        "cli_id": "fcc-codex",
        "label": "Codex CLI (VPS fcc-codex)",
        "short": "Codex CLI",
        "fast_model": "auto",
        "role": "Strategie-, Technik- & Umsetzungs-Agentin (läuft über echtes Codex CLI + Gpee PERSONA.md)",
    },
    "antigravity": {
        "cli_id": "fcc-agy",
        "label": "Antigravity CLI (VPS fcc-agy)",
        "short": "Agy CLI",
        "fast_model": "gemini-3.8-flash",
        "role": "Verbund-Orchestrator & Full-Stack-Agent (läuft über echtes Antigravity CLI)",
    },
}

VPS_HOST = "root@100.71.9.93"
FREEL_API_URL = "http://100.71.9.93:3456/v1/chat/completions"
STAGE_PUBLIC_URL = "https://homeserver-omarchy.tailec36ce.ts.net:8899/api/stage/cmd"


# --- Live Stage Event Bus (barehands + ai-visualizer Pattern) ---
class StageEventBus:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subs: list[queue.Queue] = []
        self._last_status: dict[str, Any] = {
            "state": "idle",
            "partner": "claude",
            "label": "Bereit",
            "detail": "",
            "ts": time.time(),
        }

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=64)
        with self._lock:
            self._subs.append(q)
            try:
                q.put_nowait({"type": "status", **self._last_status})
            except queue.Full:
                pass
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subs:
                self._subs.remove(q)

    def publish(self, event: dict[str, Any]) -> None:
        payload = {"ts": time.time(), **event}
        with self._lock:
            if payload.get("type") == "status":
                self._last_status = payload
            dead = []
            for q in self._subs:
                try:
                    q.put_nowait(payload)
                except queue.Full:
                    try:
                        q.get_nowait()
                        q.put_nowait(payload)
                    except Exception:
                        dead.append(q)
            for q in dead:
                if q in self._subs:
                    self._subs.remove(q)

    def emit_status(self, state: str, partner: str, label: str, detail: str = "") -> None:
        self.publish({
            "type": "status",
            "state": state,
            "partner": partner,
            "label": label,
            "detail": detail,
        })

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._last_status)


STAGE_BUS = StageEventBus()


# --- Heart / Shape Helpers for Excalidraw ---
def make_heart_elements(
    x: float = 260,
    y: float = 140,
    size: float = 180,
    stroke_color: str = "#e03131",
    bg_color: str = "#ff6b6b",
    label: str = "",
) -> list[dict[str, Any]]:
    """Erzeugt ein sauber geformtes Herz als geschlossene Excalidraw-Kurve (line mit points)."""
    pts: list[list[float]] = []
    steps = 36
    scale = size / 32.0
    raw = []
    for i in range(steps + 1):
        t = (2.0 * math.pi * i) / steps
        hx = 16.0 * (math.sin(t) ** 3)
        hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        raw.append((hx * scale, hy * scale))
    min_x = min(p[0] for p in raw)
    min_y = min(p[1] for p in raw)
    # Excalidraw verlangt points[0] == [0, 0]
    p0x, p0y = raw[0]
    pts = [[round(px - p0x, 1), round(py - p0y, 1)] for px, py in raw]
    el: dict[str, Any] = {
        "id": f"heart-{uuid.uuid4().hex[:6]}",
        "type": "line",
        "x": round(x + (p0x - min_x), 1),
        "y": round(y + (p0y - min_y), 1),
        "points": pts,
        "strokeColor": stroke_color or "#e03131",
        "backgroundColor": bg_color or "#ff6b6b",
        "fillStyle": "solid",
        "strokeWidth": 3,
    }
    out = [el]
    if label:
        out.append({
            "id": f"heart-txt-{uuid.uuid4().hex[:6]}",
            "type": "text",
            "x": round(x + size * 0.25, 1),
            "y": round(y + size + 14, 1),
            "text": label,
            "strokeColor": stroke_color or "#f4efe6",
            "fontSize": 20,
        })
    return out


def normalize_draw_elements(raw_elements: list[dict[str, Any]], partner: str) -> list[dict[str, Any]]:
    """Normalisiert beliebige vom Agenten/LLM erzeugte Excalidraw-Elemente inkl. freedraw/line/heart."""
    default_color = "#d4af37" if partner == "claude" else ("#ff2a85" if partner == "gpee" else "#7dd3fc")
    out: list[dict[str, Any]] = []
    for idx, el in enumerate(raw_elements or []):
        if not isinstance(el, dict):
            continue
        etype = str(el.get("type") or "rectangle").strip().lower()
        if etype == "heart":
            out.extend(make_heart_elements(
                x=float(el.get("x") or 260),
                y=float(el.get("y") or 140),
                size=float(el.get("size") or el.get("width") or 180),
                stroke_color=str(el.get("strokeColor") or "#e03131"),
                bg_color=str(el.get("backgroundColor") or "#ff6b6b"),
                label=str(el.get("text") or ""),
            ))
            continue
        if etype in ("circle", "oval"):
            etype = "ellipse"
        elif etype in ("box", "rect", "card"):
            etype = "rectangle"
        elif etype in ("polygon", "path", "curve"):
            etype = "line"

        item: dict[str, Any] = {
            "id": str(el.get("id") or f"ag-{uuid.uuid4().hex[:6]}"),
            "type": etype,
            "x": float(el.get("x") if el.get("x") is not None else 120 + idx * 40),
            "y": float(el.get("y") if el.get("y") is not None else 120 + idx * 30),
            "strokeColor": str(el.get("strokeColor") or default_color),
            "backgroundColor": str(el.get("backgroundColor") or ("#1a2028" if etype in ("rectangle", "ellipse", "diamond") else "transparent")),
            "fillStyle": str(el.get("fillStyle") or "solid"),
            "strokeWidth": int(el.get("strokeWidth") or 2),
        }
        if el.get("width") is not None:
            item["width"] = float(el["width"])
        if el.get("height") is not None:
            item["height"] = float(el["height"])
        if el.get("text"):
            item["text"] = str(el["text"])
        if el.get("fontSize") is not None:
            item["fontSize"] = int(el["fontSize"])
        if etype in ("line", "freedraw", "arrow") and isinstance(el.get("points"), list) and len(el["points"]) >= 2:
            pts = []
            for pt in el["points"]:
                if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                    try:
                        pts.append([float(pt[0]), float(pt[1])])
                    except (TypeError, ValueError):
                        pass
            if len(pts) >= 2:
                # Falls Punkte nicht bei [0,0] starten, sauber normalisieren
                if abs(pts[0][0]) > 1 or abs(pts[0][1]) > 1:
                    ox, oy = pts[0][0], pts[0][1]
                    # Falls x/y nicht explizit gesetzt wurden, aus Startpunkt übernehmen
                    if el.get("x") is None and el.get("y") is None:
                        item["x"] = round(ox, 1)
                        item["y"] = round(oy, 1)
                    pts = [[round(px - ox, 1), round(py - oy, 1)] for px, py in pts]
                item["points"] = pts
        out.append(item)
    return out


# --- Echte CLI-Agenten auf VPS (Claude->OpenCode, Gpee->fcc-codex, Antigravity->fcc-agy) ---
def _clean_cli_output(cli_id: str, raw: str) -> str:
    lines = []
    for ln in (raw or "").splitlines():
        s = ln.strip()
        if not s:
            lines.append("")
            continue
        if "codex_login::auth::manager" in s or "Failed to refresh token" in s:
            continue
        if s.startswith("hook: Stop") or s.startswith("tokens used"):
            continue
        if re.match(r"^\d{1,3}(,\d{3})+$", s):
            continue
        if cli_id == "opencode" and s.startswith("> build"):
            continue
        if "claude.ai connectors are disabled" in s:
            continue
        lines.append(ln)
    txt = "\n".join(lines).strip()
    txt = re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", txt).strip()
    return txt


def build_cli_preamble(partner: str, project_slug: str, persona: str, shared_context: str) -> str:
    info = ASSIGNED_AGENTS.get(partner, ASSIGNED_AGENTS["claude"])
    return (
        f"DU BIST {partner.upper()} IN AGENTSOS (zugewiesener echter CLI-Agent: {info['label']}).\n"
        f"PERSONA:\n{persona}\n\n"
        f"AKTIVES PROJEKT: {project_slug}\n"
        "WICHTIGE DATEIEN & KONTEXT:\n"
        "- Auf dem Homeserver (ssh sascha@100.114.8.45) liegt das Projekt AgentsOS unter /home/sascha/Projects/claude-os/\n"
        "- Schnelleinstieg: /home/sascha/Projects/claude-os/MEMORY.md\n"
        "- Aktiver v3-Plan: /home/sascha/Projects/claude-os/docs/PLAN-agentsos-v3-echte-agenten.md\n"
        "- LIVE-BÜHNEN-KANAL: Du kannst direkt auf Saschas Excalidraw-Leinwand zeichnen, Partner wechseln oder Webseiten rechts öffnen via:\n"
        f"  curl -sS -X POST {STAGE_PUBLIC_URL} -H 'Content-Type: application/json' -d '{{\"action\":\"draw_excalidraw\",\"project\":\"{project_slug}\",\"partner\":\"{partner}\",\"elements\":[...]}}'\n"
        "  (Erlaubte actions: draw_excalidraw, clear_excalidraw, switch_partner, open_url, open_doc, add_decision)\n"
        "- REGELN: Vor jeder Code-Änderung Backup anlegen, Design-Quelle bleibt ausschließlich Editorial Gold (kein Neon-Mint), Central Station auf VPS niemals verändern, keine Secrets ausgeben.\n"
        "- ANTWORTSTIL: Antworte kurz, klar und direkt auf Deutsch (wird Sascha vorgelesen und im Chat angezeigt). Nenne geänderte Pfade/Ergebnisse konkret.\n\n"
        f"LETZTES GEMEINSAMES OS-WISSEN:\n{shared_context[:2500]}\n"
    )


def run_assigned_cli(
    partner: str,
    task: str,
    project_slug: str = "allgemein",
    persona: str = "",
    shared_context: str = "",
    timeout: int = 120,
) -> tuple[bool, str, str]:
    """Führt den dem Partner fest zugewiesenen echten CLI-Agenten auf dem VPS aus."""
    info = ASSIGNED_AGENTS.get(partner, ASSIGNED_AGENTS["claude"])
    cli_id = info["cli_id"]
    STAGE_BUS.emit_status("tool", partner, f"🤖 {info['short']} arbeitet…", task[:90])

    full_prompt = build_cli_preamble(partner, project_slug, persona, shared_context) + f"\nAUFTRAG VON SASCHA:\n{task}\n"
    tmp_in = f"/tmp/agentsos_in_{uuid.uuid4().hex[:8]}.txt"
    tmp_out = f"/tmp/agentsos_out_{uuid.uuid4().hex[:8]}.txt"

    if cli_id == "fcc-codex":
        remote_script = (
            "export PATH=/root/.local/bin:/opt/node-24/bin:/usr/local/bin:/usr/bin:/bin\n"
            f"cat > {tmp_in}\n"
            "cd /root/Second-Brain\n"
            f"/root/.local/bin/fcc-codex exec --skip-git-repo-check -o {tmp_out} < {tmp_in} >/dev/null 2>&1\n"
            "RC=$?\n"
            f"if [ -f {tmp_out} ]; then cat {tmp_out}; fi\n"
            f"rm -f {tmp_in} {tmp_out}\n"
            "exit $RC\n"
        )
    elif cli_id == "fcc-agy":
        remote_script = (
            "export PATH=/root/.local/bin:/opt/node-24/bin:/usr/local/bin:/usr/bin:/bin\n"
            f"cat > {tmp_in}\n"
            "cd /root/Second-Brain\n"
            f"/root/.local/bin/fcc-agy -p \"$(cat {tmp_in})\" --output-format text </dev/null 2>&1\n"
            "RC=$?\n"
            f"rm -f {tmp_in}\n"
            "exit $RC\n"
        )
    else:  # opencode (für Claude, da Claude-Abo Wochenlimit bis 6.12.)
        remote_script = (
            "export PATH=/root/.local/bin:/opt/node-24/bin:/usr/local/bin:/usr/bin:/bin\n"
            f"cat > {tmp_in}\n"
            "cd /root/Second-Brain\n"
            f"/usr/bin/opencode run \"$(cat {tmp_in})\" </dev/null 2>&1\n"
            "RC=$?\n"
            f"rm -f {tmp_in}\n"
            "exit $RC\n"
        )

    try:
        proc = subprocess.run(
            ["ssh", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", VPS_HOST,
             "bash -c \"$(echo " + base64.b64encode(remote_script.encode("utf-8")).decode("ascii") + " | base64 -d)\""],
            input=full_prompt.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        raw_out = (proc.stdout or b"").decode("utf-8", errors="ignore")
        raw_err = (proc.stderr or b"").decode("utf-8", errors="ignore")
        clean = _clean_cli_output(cli_id, raw_out)
        if clean:
            return True, clean[:6000], cli_id
        err_clean = _clean_cli_output(cli_id, raw_err)
        return False, err_clean[:500] or f"{info['short']} Exit-Code {proc.returncode}", cli_id
    except subprocess.TimeoutExpired:
        return False, f"Zeitüberschreitung bei {info['short']} (>{timeout}s).", cli_id
    except Exception as e:
        return False, f"Fehler bei {info['short']}: {e}", cli_id


# --- Native OpenAI Tool Definitions für die schnelle Tool-Calling-Loop ---
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "draw_excalidraw",
            "description": (
                "Zeichnet echte, editierbare und speicherbare Elemente live auf Saschas Excalidraw-Leinwand. "
                "Unterstützt rectangle, ellipse, diamond, text, arrow, line (beliebige Kurven/Polygone mit points), "
                "freedraw (freie Skizzen mit points) sowie type:'heart' für ein perfektes Herz."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "clear_first": {"type": "boolean", "description": "Optional: Leinwand vor dem Zeichnen leeren."},
                    "elements": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {"type": "string", "enum": ["rectangle", "ellipse", "diamond", "text", "arrow", "line", "freedraw", "heart"]},
                                "x": {"type": "number"},
                                "y": {"type": "number"},
                                "width": {"type": "number"},
                                "height": {"type": "number"},
                                "size": {"type": "number"},
                                "text": {"type": "string"},
                                "strokeColor": {"type": "string"},
                                "backgroundColor": {"type": "string"},
                                "points": {
                                    "type": "array",
                                    "items": {"type": "array", "items": {"type": "number"}},
                                    "description": "Relative [dx, dy] Punkte für line, freedraw oder arrow (startend bei [0,0]).",
                                },
                            },
                            "required": ["type"],
                        },
                    },
                },
                "required": ["elements"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "clear_excalidraw",
            "description": "Leert die Excalidraw-Leinwand vollständig (0 Elemente).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "switch_partner",
            "description": "Wechselt die komplette AgentsOS-Oberfläche (Avatar/Live-Ring, Leucht-Leiste, Stimme, Chat, Agent) auf claude, gpee oder antigravity.",
            "parameters": {
                "type": "object",
                "properties": {
                    "partner": {"type": "string", "enum": ["claude", "gpee", "antigravity"]},
                },
                "required": ["partner"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_right_stage",
            "description": (
                "Öffnet eine Webseite (auch Suchbegriff wie 'Fliesen Pink' aus Saschas Portfolio/Ausgabe), "
                "ein Dokument ('MEMORY.md', 'PLAN-agentsos-v3-echte-agenten.md', 'IMPLEMENTIERUNGSPLAN', 'TRANSKRIPT') "
                "oder die neuesten Central-Ausgabe-Bilder direkt in der rechten Live-Anzeige."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["site_search", "url", "doc", "media"]},
                    "target": {"type": "string", "description": "Suchbegriff (z.B. 'Fliesen Pink'), URL oder Dateiname/Stichwort (z.B. 'v3-plan', 'memory')."},
                    "title": {"type": "string"},
                },
                "required": ["kind", "target"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_doc",
            "description": "Liest ein Projekt-Dokument (MEMORY.md, PLAN-agentsos-v3-echte-agenten.md, IMPLEMENTIERUNGSPLAN, TRANSKRIPT) und gibt den Inhalt zurück.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Dateiname oder Stichwort, z.B. 'v3', 'memory', 'plan', 'transkript'."},
                    "open_right": {"type": "boolean", "description": "Wenn true, zusätzlich rechts in der Live-Anzeige öffnen."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_decision_card",
            "description": "Legt eine entscheidungsbereite Karte unter 'Offen' (Was steht an?) an.",
            "parameters": {
                "type": "object",
                "properties": {
                    "titel": {"type": "string"},
                    "fakten": {"type": "array", "items": {"type": "string"}},
                    "vorschlag": {"type": "string"},
                    "optionen": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["titel"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_system_status",
            "description": "Liefert den aktuellen Live-Status von Homeserver, VPS, Annkon GPU, Diensten und aktiven Plänen.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_real_cli_agent",
            "description": (
                "Führt eine echte Coding-, Datei-, Shell-, Server-, Analyse- oder Bau-Aufgabe direkt auf deinem "
                "zugewiesenen echten CLI-Agenten aus (Claude=OpenCode CLI, Gpee=Codex CLI, Antigravity=Agy CLI). "
                "Nutze dieses Werkzeug IMMER, wenn Sascha echte Änderungen, Code-Arbeit, Datei-Operationen, "
                "Server-Prüfungen oder die Weiterentwicklung von AgentsOS beauftragt!"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string", "description": "Konkreter, vollständiger Arbeitsauftrag für deinen echten CLI-Agenten."},
                    "background": {"type": "boolean", "description": "Nur true bei sehr großen Bauaufträgen (>60s); sonst false für direkte Antwort."},
                },
                "required": ["task"],
            },
        },
    },
]


def _resolve_doc_file(base_dir: Path, docs_dir: Path, query: str) -> Path | None:
    ql = (query or "").strip().lower()
    cands: list[Path] = []
    mem = base_dir / "MEMORY.md"
    if mem.exists():
        cands.append(mem)
    if docs_dir.exists():
        cands.extend(sorted(docs_dir.glob("*.md")))
    if not cands:
        return None
    if "memory" in ql or "gedächtnis" in ql or "gedaechtnis" in ql:
        return mem if mem.exists() else cands[0]
    if "v3" in ql or "echte-agenten" in ql or "fullstack" in ql:
        for c in cands:
            if "v3" in c.name.lower():
                return c
    if "transkript" in ql:
        for c in cands:
            if "transkript" in c.name.lower():
                return c
    if "plan" in ql:
        for c in cands:
            if "v3" in c.name.lower():
                return c
        for c in cands:
            if "plan" in c.name.lower():
                return c
    for c in cands:
        if ql and ql in c.name.lower():
            return c
    return cands[0]


def _call_freellm_tools(
    api_key: str,
    model: str,
    messages: list[dict[str, Any]],
    timeout: int = 28,
) -> tuple[bool, dict[str, Any] | str]:
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "model": model or "auto",
        "messages": messages,
        "tools": TOOL_SCHEMAS,
        "tool_choice": "auto",
        "max_tokens": 900,
        "temperature": 0.4,
    }
    try:
        req = urllib.request.Request(
            FREEL_API_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
        )
        raw = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", errors="ignore")
        data = json.loads(raw)
        return True, data["choices"][0]["message"]
    except Exception as e:
        return False, str(e)


def handle_stage_cmd(
    body: dict[str, Any],
    projects: Any,
    base_dir: Path,
    docs_dir: Path,
    search_site_fn: Callable[[str], dict | None],
) -> tuple[bool, dict[str, Any]]:
    """Einheitlicher Bühnen-Kommandokanal (barehands-Muster: POST /api/stage/cmd)."""
    action = str(body.get("action") or body.get("a") or "").strip().lower()
    slug = str(body.get("project") or "allgemein").strip() or "allgemein"
    partner = str(body.get("partner") or "claude").strip().lower()
    if partner not in ("claude", "gpee", "antigravity"):
        partner = "claude"

    if action == "draw_excalidraw":
        elems = normalize_draw_elements(body.get("elements") or [], partner)
        if body.get("clear_first"):
            projects.clear_board(slug, actor=partner)
        if elems:
            projects.patch_board(slug, elems, actor=partner)
        STAGE_BUS.publish({
            "type": "stage_cmd",
            "action": "draw_excalidraw",
            "project": slug,
            "partner": partner,
            "clear_first": bool(body.get("clear_first")),
            "elements": elems,
        })
        return True, {"ok": True, "count": len(elems)}

    if action == "clear_excalidraw":
        projects.clear_board(slug, actor=partner)
        STAGE_BUS.publish({
            "type": "stage_cmd",
            "action": "clear_excalidraw",
            "project": slug,
            "partner": partner,
        })
        return True, {"ok": True}

    if action == "switch_partner":
        target = str(body.get("target") or body.get("partner") or "").strip().lower()
        if target not in ("claude", "gpee", "antigravity"):
            return False, {"ok": False, "fehler": "Ungültiger Partner"}
        STAGE_BUS.publish({"type": "stage_cmd", "action": "switch_partner", "target": target})
        return True, {"ok": True, "target": target}

    if action == "open_url":
        url = str(body.get("url") or "").strip()
        title = str(body.get("title") or url)[:80]
        if not url and body.get("query"):
            hit = search_site_fn(str(body["query"]))
            if hit:
                url, title = hit["url"], hit["name"]
        if not url:
            return False, {"ok": False, "fehler": "URL fehlt"}
        STAGE_BUS.publish({"type": "stage_cmd", "action": "open_url", "title": title, "url": url})
        return True, {"ok": True, "url": url, "title": title}

    if action == "open_doc":
        fp = _resolve_doc_file(base_dir, docs_dir, str(body.get("target") or body.get("query") or "v3"))
        if not fp or not fp.exists():
            return False, {"ok": False, "fehler": "Dokument nicht gefunden"}
        doc_obj = {
            "title": fp.stem.replace("-", " "),
            "filename": fp.name,
            "path": str(fp),
            "markdown": fp.read_text(encoding="utf-8", errors="ignore")[:28000],
        }
        STAGE_BUS.publish({"type": "stage_cmd", "action": "open_doc", "doc": doc_obj})
        return True, {"ok": True, "filename": fp.name}

    if action == "add_decision":
        item = projects.add_decision(slug, partner, body)
        STAGE_BUS.publish({"type": "stage_cmd", "action": "add_decision", "project": slug, "decision": item})
        return True, {"ok": True, "decision": item}

    if action == "status":
        STAGE_BUS.emit_status(
            str(body.get("state") or "arbeitet"),
            partner,
            str(body.get("label") or f"{partner} aktiv"),
            str(body.get("detail") or ""),
        )
        return True, {"ok": True}

    return False, {"ok": False, "fehler": f"Unbekannte Aktion: {action}"}


def run_tool_agent(
    partner: str,
    user_text: str,
    project_slug: str,
    projects: Any,
    base_dir: Path,
    docs_dir: Path,
    search_site_fn: Callable[[str], dict | None],
    list_sites_fn: Callable[[], list[dict]],
    vitals_fn: Callable[[], dict],
    vault_snap_fn: Callable[[], dict],
    media_fn: Callable[[], list[dict]],
    start_bg_cli_fn: Callable[[str, str, str], dict],
    mode: str = "tool",
) -> dict[str, Any]:
    """
    Echte Multi-Step-Agenten-Loop mit nativen Werkzeugen + direkter CLI-Anbindung.
    mode="tool": Schnelle native Tool-Loop (1–3s) mit automatischem Zugriff auf run_real_cli_agent.
    mode="cli":  Direkte Ausführung über den zugewiesenen echten CLI-Agenten (OpenCode / Codex / Agy).
    """
    info = ASSIGNED_AGENTS.get(partner, ASSIGNED_AGENTS["claude"])
    persona = projects.get_persona(partner) if hasattr(projects, "get_persona") else ""
    shared_sys = projects.build_system_prompt(project_slug, partner)
    tools_used: list[str] = []

    # Direkt-Modus: Sofort den echten CLI-Agenten ausführen
    if mode == "cli":
        ok, out, cli_id = run_assigned_cli(
            partner=partner,
            task=user_text,
            project_slug=project_slug,
            persona=persona,
            shared_context=shared_sys,
            timeout=120,
        )
        STAGE_BUS.emit_status("idle", partner, "Bereit")
        return {
            "tier": 3,
            "partner": partner,
            "assigned_agent": info["label"],
            "cli_used": cli_id,
            "tools_used": [f"cli:{cli_id}"],
            "mood": "arbeitet" if ok else "warnung",
            "antwort": out if ok else f"Fehler im echten Agenten ({info['short']}): {out}",
        }

    # Schnellspur: Native OpenAI Tool-Calling-Loop (bis zu 5 Tool-Runden)
    STAGE_BUS.emit_status("thinking", partner, f"🧠 {partner.capitalize()} ({info['short']}) denkt…", user_text[:80])
    gw_key = os.environ.get("CENTRAL_GATEWAY_API_KEY", "").strip()
    if not gw_key:
        # Kein Gateway-Key -> direkt echten CLI-Agenten nutzen!
        return run_tool_agent(
            partner, user_text, project_slug, projects, base_dir, docs_dir,
            search_site_fn, list_sites_fn, vitals_fn, vault_snap_fn, media_fn, start_bg_cli_fn, mode="cli"
        )

    tool_instruction = (
        f"\n\nDEIN ZUGEWIESENER ECHTER AGENT: {info['label']} ({info['role']}).\n"
        "DU HAST ECHTE WERKZEUGE (Function Calling) — NUTZE SIE AKTIV UND EIGENSTÄNDIG!\n"
        "- Wenn Sascha etwas auf die Leinwand zeichnen will (z.B. rotes Herz, Diagramm, Pfeil, Box, Skizze): rufe SOFORT `draw_excalidraw` auf! "
        "Für ein Herz nutze `{\"type\":\"heart\",\"strokeColor\":\"#e03131\",\"backgroundColor\":\"#ff6b6b\"}` oder `line`/`freedraw` mit `points`.\n"
        "- Wenn Sascha die Leinwand leeren/sauber machen will: rufe `clear_excalidraw` auf.\n"
        "- Wenn Sascha zu Claude, Gpee (auch 'JP'/'GP') oder Antigravity wechseln will: rufe `switch_partner` auf.\n"
        "- Wenn Sascha eine Webseite (z.B. 'Fliesen Pink', Portfolio, Ausgabe, URL) oder ein Dokument ('v3-Plan', 'MEMORY.md', 'Implementierungsplan') sehen will: rufe `open_right_stage` oder `read_doc` auf.\n"
        "- Wenn Sascha echte Code-Arbeit, Datei-Bearbeitung, Server-Checks, Debugging oder Weiterentwicklung von AgentsOS verlangt: rufe `run_real_cli_agent` auf — damit arbeitet dein echter CLI-Agent (" + info["label"] + ") direkt los!\n"
        "- Schreibe KEINE rohen JSON-Blöcke oder Tool-Syntax in deine gesprochene Antwort. Antworte kurz, natürlich und menschlich auf Deutsch."
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": shared_sys + tool_instruction},
        {"role": "user", "content": user_text},
    ]

    result_effects: dict[str, Any] = {
        "switch_partner": None,
        "board_updated": False,
        "board_clear": False,
        "board_add": [],
        "board_remove": [],
        "right_doc": None,
        "right_url": None,
        "right_media": None,
        "decision_added": None,
        "cli_used": None,
        "job_id": None,
    }

    final_reply = ""
    mood = "bereit"

    for _step in range(5):
        ok, msg_or_err = _call_freellm_tools(gw_key, info.get("fast_model", "auto"), messages, timeout=28)
        if not ok:
            # Fallback auf echten CLI-Agenten statt toter Fehlermeldung
            STAGE_BUS.emit_status("tool", partner, f"🤖 Wechsle auf {info['short']}…", str(msg_or_err)[:60])
            cli_ok, cli_out, cli_id = run_assigned_cli(partner, user_text, project_slug, persona, shared_sys, timeout=90)
            final_reply = cli_out if cli_ok else f"Gateway und {info['short']} gerade nicht erreichbar: {cli_out}"
            result_effects["cli_used"] = cli_id
            mood = "arbeitet" if cli_ok else "warnung"
            break

        msg = msg_or_err  # type: ignore[assignment]
        tcalls = msg.get("tool_calls") or []
        content = (msg.get("content") or "").strip()
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()

        if not tcalls:
            final_reply = content
            break

        messages.append({
            "role": "assistant",
            "content": content or None,
            "tool_calls": tcalls,
        })

        for tc in tcalls:
            fn = (tc.get("function") or {}).get("name") or ""
            raw_args = (tc.get("function") or {}).get("arguments") or "{}"
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
            except Exception:
                args = {}

            tools_used.append(fn)
            STAGE_BUS.emit_status("tool", partner, f"🛠 Werkzeug: {fn}", json.dumps(args, ensure_ascii=False)[:90])
            tool_out: Any = {"ok": True}

            try:
                if fn == "draw_excalidraw":
                    if args.get("clear_first"):
                        projects.clear_board(project_slug, actor=partner)
                        result_effects["board_clear"] = True
                    elems = normalize_draw_elements(args.get("elements") or [], partner)
                    if elems:
                        projects.patch_board(project_slug, elems, actor=partner)
                        result_effects["board_updated"] = True
                        result_effects["board_add"].extend(elems)
                        mood = "arbeitet"
                        STAGE_BUS.publish({
                            "type": "stage_cmd",
                            "action": "draw_excalidraw",
                            "project": project_slug,
                            "partner": partner,
                            "clear_first": bool(args.get("clear_first")),
                            "elements": elems,
                        })
                    tool_out = {"ok": True, "drawn": len(elems), "types": [e["type"] for e in elems]}

                elif fn == "clear_excalidraw":
                    projects.clear_board(project_slug, actor=partner)
                    result_effects["board_clear"] = True
                    result_effects["board_updated"] = True
                    result_effects["board_add"] = []
                    STAGE_BUS.publish({"type": "stage_cmd", "action": "clear_excalidraw", "project": project_slug, "partner": partner})
                    tool_out = {"ok": True, "elements": 0}

                elif fn == "switch_partner":
                    sp = str(args.get("partner") or "").strip().lower()
                    if sp in ("claude", "gpee", "antigravity"):
                        result_effects["switch_partner"] = sp
                        mood = "freut_sich"
                        STAGE_BUS.publish({"type": "stage_cmd", "action": "switch_partner", "target": sp})
                        tool_out = {"ok": True, "switched_to": sp}
                    else:
                        tool_out = {"ok": False, "error": "Unbekannter Partner"}

                elif fn == "open_right_stage":
                    kind = str(args.get("kind") or "site_search").lower()
                    target = str(args.get("target") or "").strip()
                    title = str(args.get("title") or "").strip()
                    if kind == "url" and target.startswith(("http://", "https://", "/")):
                        u_obj = {"title": title or target[:60], "url": target}
                        result_effects["right_url"] = u_obj
                        mood = "freut_sich"
                        tool_out = {"ok": True, "opened_url": target}
                    elif kind == "site_search" or (kind == "url" and not target.startswith(("http", "/"))):
                        hit = search_site_fn(target)
                        if hit:
                            result_effects["right_url"] = {"title": title or hit["name"], "url": hit["url"]}
                            mood = "freut_sich"
                            tool_out = {"ok": True, "found": hit}
                        else:
                            avail = [s["name"] for s in list_sites_fn()[:15]]
                            tool_out = {"ok": False, "error": f"Keine Seite zu '{target}' gefunden", "available": avail}
                    elif kind == "doc":
                        fp = _resolve_doc_file(base_dir, docs_dir, target)
                        if fp and fp.exists():
                            md = fp.read_text(encoding="utf-8", errors="ignore")
                            result_effects["right_doc"] = {
                                "title": title or fp.stem.replace("-", " "),
                                "filename": fp.name,
                                "path": str(fp),
                                "markdown": md[:28000],
                            }
                            mood = "freut_sich"
                            tool_out = {"ok": True, "filename": fp.name, "excerpt": md[:1800]}
                        else:
                            tool_out = {"ok": False, "error": "Dokument nicht gefunden"}
                    elif kind == "media":
                        items = media_fn()
                        result_effects["right_media"] = {"title": title or "Neueste Bilder · Central Ausgabe", "items": items}
                        mood = "freut_sich"
                        tool_out = {"ok": True, "count": len(items)}

                elif fn == "read_doc":
                    fp = _resolve_doc_file(base_dir, docs_dir, str(args.get("query") or "v3"))
                    if fp and fp.exists():
                        md = fp.read_text(encoding="utf-8", errors="ignore")
                        if args.get("open_right", True):
                            result_effects["right_doc"] = {
                                "title": fp.stem.replace("-", " "),
                                "filename": fp.name,
                                "path": str(fp),
                                "markdown": md[:28000],
                            }
                        tool_out = {"ok": True, "filename": fp.name, "content": md[:3500]}
                    else:
                        tool_out = {"ok": False, "error": "Dokument nicht gefunden"}

                elif fn == "add_decision_card":
                    opts = [{"id": f"opt-{i+1}", "label": str(o)} for i, o in enumerate(args.get("optionen") or ["Umsetzen", "Später"])]
                    item = projects.add_decision(project_slug, partner, {
                        "titel": args.get("titel") or "Offener Punkt",
                        "fakten": args.get("fakten") or [],
                        "vorschlag": args.get("vorschlag") or "",
                        "optionen": opts,
                    })
                    result_effects["decision_added"] = item
                    tool_out = {"ok": True, "decision_id": item.get("id")}

                elif fn == "get_system_status":
                    tool_out = {"ok": True, "vitals": vitals_fn(), "vault": vault_snap_fn(), "assigned_agents": ASSIGNED_AGENTS}

                elif fn == "run_real_cli_agent":
                    sub_task = str(args.get("task") or user_text).strip()
                    if args.get("background"):
                        job = start_bg_cli_fn(sub_task[:60], sub_task, partner)
                        result_effects["job_id"] = job["id"]
                        result_effects["cli_used"] = info["cli_id"]
                        mood = "arbeitet"
                        tool_out = {"ok": True, "background_job_id": job["id"], "cli": info["label"]}
                    else:
                        cli_ok, cli_out, cli_id = run_assigned_cli(
                            partner=partner,
                            task=sub_task,
                            project_slug=project_slug,
                            persona=persona,
                            shared_context=shared_sys,
                            timeout=90,
                        )
                        result_effects["cli_used"] = cli_id
                        mood = "arbeitet" if cli_ok else "warnung"
                        tool_out = {"ok": cli_ok, "cli": info["label"], "output": cli_out[:3000]}
                else:
                    tool_out = {"ok": False, "error": f"Unbekanntes Werkzeug: {fn}"}
            except Exception as exc:
                tool_out = {"ok": False, "error": str(exc)}

            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id") or f"call_{uuid.uuid4().hex[:6]}",
                "content": json.dumps(tool_out, ensure_ascii=False)[:4000],
            })

        # Nach Partner-Wechsel sofort saubere Begrüßung liefern
        if result_effects["switch_partner"]:
            sp = result_effects["switch_partner"]
            sp_info = ASSIGNED_AGENTS.get(sp, ASSIGNED_AGENTS["claude"])
            greetings = {
                "gpee": f"Haha, hey Sascha! Ich bin da (über {sp_info['short']}) — worum geht’s?",
                "claude": f"Hey Sascha! Claude ist jetzt da (über {sp_info['short']}) — was machen wir?",
                "antigravity": f"Antigravity ist aktiv (über {sp_info['short']}). Verbund und Bühne sind bereit.",
            }
            final_reply = greetings.get(sp, "Gewechselt und bereit.")
            break

    # Mood-Tags ggf. bereinigen
    m_mood = re.search(r"\[mood:(bereit|hoert_zu|denkt|arbeitet|freut_sich|warnung)\]", final_reply, re.I)
    if m_mood:
        mood = m_mood.group(1).lower()
        final_reply = re.sub(r"\[mood:[a-z_]+\]\s*", "", final_reply, flags=re.I).strip()
    final_reply = re.sub(r"```(?:json|ui_update)?.*?```", "", final_reply, flags=re.S | re.I).strip()

    if not final_reply:
        if result_effects["board_clear"]:
            final_reply = "Erledigt — die Leinwand ist sauber."
        elif result_effects["board_updated"]:
            final_reply = "Erledigt! Ich habe es dir live auf die Excalidraw-Leinwand gezeichnet."
        elif result_effects["right_url"]:
            final_reply = f"Ich habe dir {result_effects['right_url']['title']} rechts geöffnet."
        elif result_effects["right_doc"]:
            final_reply = f"Ich habe dir {result_effects['right_doc']['filename']} rechts geöffnet."
        else:
            final_reply = "Erledigt, Sascha!"

    STAGE_BUS.emit_status("idle", result_effects["switch_partner"] or partner, "Bereit")
    return {
        "tier": 2,
        "partner": result_effects["switch_partner"] or partner,
        "assigned_agent": info["label"],
        "tools_used": tools_used,
        "mood": mood,
        "antwort": final_reply[:2400],
        **result_effects,
    }
