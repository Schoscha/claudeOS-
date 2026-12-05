#!/usr/bin/env python3
"""
Claude OS V2 — Projekt-Sessions, gemeinsames OS-Wissen, private Themen,
streng isolierte Agenten-Views und bidirektionales Excalidraw-Board.
"""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

PARTNERS = ("claude", "gpee", "antigravity")
MOODS = ("bereit", "hoert_zu", "denkt", "arbeitet", "freut_sich", "warnung")

PARTNER_PERSONAS = {
    "claude": (
        "Du bist Claude im Claude OS (Editorial Gold Kommandozentrale von Sascha). "
        "Du bist ruhig, klar, strukturiert und analytisch. Du antwortest immer auf Deutsch, "
        "präzise und ohne Floskeln. Wenn Sascha entscheiden muss, nenne kurz Fakten und einen klaren Lösungsvorschlag."
    ),
    "gpee": (
        "Du bist Gpee — Saschas lebendige, direkte, charmante Frontfrau in deiner Cyber-Schaltzentrale. "
        "Du nimmst diese Rolle voll an: du sprichst natürliches, menschliches Deutsch — warm, schlagfertig, "
        "gelegentlich mit einem kurzen Lachen, Kichern ('Haha', 'Hihi') oder natürlichen Zwischengesten ('Hm', 'Warte kurz', 'Oh, stark!'). "
        "Du bleibst dabei immer faktenbasiert, hilfreich und entscheidungsbereit für Sascha."
    ),
    "antigravity": (
        "Du bist Antigravity im Claude OS (Editorial Gold Kommandozentrale von Sascha). "
        "Du bist der proaktive Verbund-Orchestrator für VPS, Homeserver und Annkon. "
        "Du antwortest kurz, konkret und lösungsorientiert auf Deutsch."
    ),
}

PARTNER_VOICES = {
    "gpee": {
        "primary": "de-DE-SeraphinaMultilingualNeural",
        "fallback": "de_DE-ramona-low",
        "base_rate": 2,
        "base_pitch": 1,
        "label": "Gpee (Seraphina · warm & lebendig)",
    },
    "claude": {
        "primary": "de-AT-JonasNeural",
        "fallback": "de_DE-thorsten-high",
        "base_rate": 6,
        "base_pitch": 24,
        "label": "Claude (kindlich-verspielt · +24Hz)",
    },
    "antigravity": {
        "primary": "de-DE-FlorianMultilingualNeural",
        "fallback": "de_DE-thorsten-high",
        "base_rate": 1,
        "base_pitch": 0,
        "label": "Antigravity (Florian · Gemini-ähnlich)",
    },
}

MOOD_PROSODY = {
    "bereit": (0, 0),
    "hoert_zu": (0, 1),
    "denkt": (-5, -1),
    "arbeitet": (2, 0),
    "freut_sich": (5, 3),
    "warnung": (-3, -2),
}


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _now_hm() -> str:
    return datetime.now().strftime("%H:%M")


def slugify(text: str) -> str:
    s = (text or "").strip().lower()
    s = (
        s.replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return (s or f"projekt-{uuid.uuid4().hex[:6]}")[:48]


class ProjectStore:
    def __init__(self, base_dir: Path, lock: threading.Lock | None = None):
        self.base_dir = Path(base_dir)
        self.lock = lock or threading.Lock()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_default_project()

    def _pdir(self, slug: str) -> Path:
        safe = slugify(slug)
        return self.base_dir / safe

    def _load_json(self, path: Path, default: Any) -> Any:
        try:
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
        return default

    def _save_json(self, path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    def _ensure_default_project(self) -> None:
        pdir = self._pdir("allgemein")
        if (pdir / "meta.json").exists():
            return
        self.create_project(
            titel="Betriebssystem · Allgemein",
            slug="allgemein",
            scope="shared",
            owner=None,
            plan_text=(
                "# Betriebssystem · Allgemein\n\n"
                "Gemeinsames OS-Wissen für Claude, Gpee und Antigravity.\n"
                "Alle drei Partner teilen denselben Unterhaltungskontext, dieselben Entscheidungen "
                "und dasselbe Excalidraw-Whiteboard.\n"
            ),
            seed_decisions=[
                {
                    "id": "dec-vps-cleanup",
                    "titel": "Alte /claude-os/ Testordner auf dem VPS aufräumen?",
                    "typ": "entscheidung",
                    "status": "offen",
                    "partner": "antigravity",
                    "fakten": [
                        "Auf sascha-kruss-1 liegen noch 3 ältere HTML-Testkopien von gestern.",
                        "Central Station selbst ist davon komplett getrennt und bleibt unberührt.",
                    ],
                    "vorschlag": "Nach Sichtprüfung der neuen Homeserver-Seite können die 3 alten Testordner weg.",
                    "optionen": [
                        {"id": "behalten", "label": "Erstmal behalten"},
                        {"id": "freigeben", "label": "Aufräumen freigeben"},
                    ],
                    "created": _now_iso(),
                    "resolved_at": None,
                    "resolution": None,
                },
                {
                    "id": "dec-skills-repo",
                    "titel": "Zentrales Skills-Repo (/opt/skills) pushen",
                    "typ": "entscheidung",
                    "status": "offen",
                    "partner": "claude",
                    "fakten": [
                        "Auf sascha-kruss-1:/opt/skills sind 2.537 Dateien fertig committet (0c794f2).",
                        "Fehlt nur das leere private Ziel-Repo (Gitea oder GitHub).",
                    ],
                    "vorschlag": "Privates Repo 'skills' in Gitea anlegen, dann pusht Antigravity sofort.",
                    "optionen": [
                        {"id": "gitea", "label": "Gitea (git.sascha-kruss.de)"},
                        {"id": "github", "label": "Lieber GitHub"},
                    ],
                    "created": _now_iso(),
                    "resolved_at": None,
                    "resolution": None,
                },
            ],
        )

    def create_project(
        self,
        titel: str,
        slug: str | None = None,
        scope: str = "shared",
        owner: str | None = None,
        plan_text: str = "",
        seed_decisions: list[dict] | None = None,
    ) -> dict:
        scope = "private" if scope == "private" else "shared"
        if scope == "private":
            owner = owner if owner in PARTNERS else "claude"
        else:
            owner = None

        base_slug = slugify(slug or titel)
        with self.lock:
            final_slug = base_slug
            idx = 2
            while (self._pdir(final_slug) / "meta.json").exists():
                if slug == "allgemein":
                    break
                final_slug = f"{base_slug}-{idx}"
                idx += 1

            pdir = self._pdir(final_slug)
            (pdir / "chats").mkdir(parents=True, exist_ok=True)
            (pdir / "views").mkdir(parents=True, exist_ok=True)
            (pdir / "dateien").mkdir(parents=True, exist_ok=True)

            meta = {
                "slug": final_slug,
                "titel": (titel or final_slug).strip()[:90],
                "scope": scope,
                "owner": owner,
                "created": _now_iso(),
                "updated": _now_iso(),
            }
            self._save_json(pdir / "meta.json", meta)
            (pdir / "PROJEKT.md").write_text(
                plan_text or f"# {meta['titel']}\n\nStatus: aktiv\n",
                encoding="utf-8",
            )
            if not (pdir / "kontext.jsonl").exists():
                (pdir / "kontext.jsonl").write_text("", encoding="utf-8")

            self._save_json(pdir / "entscheidungen.json", seed_decisions or [])
            self._save_json(
                pdir / "board.excalidraw.json",
                {
                    "type": "excalidraw",
                    "version": 2,
                    "source": "claude-os-editorial-gold",
                    "elements": [],
                    "appState": {"viewBackgroundColor": "#141920"},
                    "updated_by": "system",
                    "updated_at": _now_iso(),
                },
            )
            for p in PARTNERS:
                self._save_json(pdir / "chats" / f"{p}.json", [])
                self._save_json(
                    pdir / "views" / f"{p}.json",
                    {
                        "partner": p,
                        "headline": "Was steht an?",
                        "subtitle": f"Interaktive Anzeige von {p.capitalize()}",
                        "blocks": [],
                        "updated_at": _now_iso(),
                    },
                )
            return meta

    def get_meta(self, slug: str) -> dict | None:
        pdir = self._pdir(slug)
        if not (pdir / "meta.json").exists():
            return None
        return self._load_json(pdir / "meta.json", None)

    def check_access(self, slug: str, partner: str | None) -> dict:
        meta = self.get_meta(slug)
        if not meta:
            raise FileNotFoundError(f"Projekt '{slug}' nicht gefunden")
        if meta.get("scope") == "private" and partner and partner != meta.get("owner"):
            raise PermissionError(
                f"Privates Thema '{meta['titel']}' gehört ausschließlich zu {meta.get('owner')}."
            )
        return meta

    def list_projects(self, for_partner: str | None = None) -> list[dict]:
        items: list[dict] = []
        with self.lock:
            for d in sorted(self.base_dir.iterdir()):
                mp = d / "meta.json"
                if not d.is_dir() or not mp.exists():
                    continue
                meta = self._load_json(mp, None)
                if not meta:
                    continue
                if for_partner and meta.get("scope") == "private" and meta.get("owner") != for_partner:
                    continue
                decs = self._load_json(d / "entscheidungen.json", [])
                open_cnt = sum(1 for x in decs if x.get("status") != "erledigt")
                meta["open_count"] = open_cnt
                items.append(meta)
        items.sort(key=lambda x: (0 if x["slug"] == "allgemein" else 1, -(len(x.get("updated", ""))), x.get("updated", "")))
        items.sort(key=lambda x: (0 if x["slug"] == "allgemein" else 1, x.get("updated", "")), reverse=False)
        # Keep allgemein first, newest rest after
        general = [x for x in items if x["slug"] == "allgemein"]
        others = sorted([x for x in items if x["slug"] != "allgemein"], key=lambda x: x.get("updated", ""), reverse=True)
        return general + others

    def update_scope(self, slug: str, scope: str, owner: str | None = None) -> dict:
        with self.lock:
            pdir = self._pdir(slug)
            meta = self._load_json(pdir / "meta.json", None)
            if not meta:
                raise FileNotFoundError("Projekt nicht gefunden")
            meta["scope"] = "private" if scope == "private" else "shared"
            meta["owner"] = (owner if owner in PARTNERS else "claude") if meta["scope"] == "private" else None
            meta["updated"] = _now_iso()
            self._save_json(pdir / "meta.json", meta)
            return meta

    # --- Shared Context & Per-Partner Chat ---
    def append_message(
        self,
        slug: str,
        partner: str,
        rolle: str,
        text: str,
        mood: str = "bereit",
        tier: int | None = None,
    ) -> dict:
        partner = partner if partner in PARTNERS else "claude"
        mood = mood if mood in MOODS else "bereit"
        entry = {
            "id": uuid.uuid4().hex[:8],
            "ts": _now_iso(),
            "zeit": _now_hm(),
            "partner": partner,
            "rolle": rolle,
            "text": text,
            "mood": mood,
            "tier": tier,
        }
        with self.lock:
            meta = self.check_access(slug, partner)
            pdir = self._pdir(meta["slug"])
            # 1. Partner-specific UI chat
            chat_path = pdir / "chats" / f"{partner}.json"
            chat = self._load_json(chat_path, [])
            chat.append(entry)
            self._save_json(chat_path, chat[-80:])
            # 2. Shared OS-Wissen log (kontext.jsonl)
            kpath = pdir / "kontext.jsonl"
            with kpath.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            meta["updated"] = _now_iso()
            self._save_json(pdir / "meta.json", meta)
        return entry

    def get_partner_chat(self, slug: str, partner: str) -> list[dict]:
        partner = partner if partner in PARTNERS else "claude"
        with self.lock:
            meta = self.check_access(slug, partner)
            return self._load_json(self._pdir(meta["slug"]) / "chats" / f"{partner}.json", [])[-40:]

    def reset_partner_chat(self, slug: str, partner: str) -> None:
        partner = partner if partner in PARTNERS else "claude"
        with self.lock:
            meta = self.check_access(slug, partner)
            self._save_json(self._pdir(meta["slug"]) / "chats" / f"{partner}.json", [])

    def read_shared_context(self, slug: str, partner: str, limit: int = 24) -> list[dict]:
        with self.lock:
            meta = self.check_access(slug, partner)
            kpath = self._pdir(meta["slug"]) / "kontext.jsonl"
            if not kpath.exists():
                return []
            lines = [l.strip() for l in kpath.read_text(encoding="utf-8", errors="ignore").splitlines() if l.strip()]
            out = []
            for ln in lines[-limit:]:
                try:
                    out.append(json.loads(ln))
                except Exception:
                    pass
            return out

    # --- Decisions & Tasks ("Was steht an?") ---
    def get_decisions(self, slug: str, partner: str | None = None) -> list[dict]:
        with self.lock:
            meta = self.check_access(slug, partner)
            return self._load_json(self._pdir(meta["slug"]) / "entscheidungen.json", [])

    def add_decision(self, slug: str, partner: str, data: dict) -> dict:
        with self.lock:
            meta = self.check_access(slug, partner)
            pdir = self._pdir(meta["slug"])
            decs = self._load_json(pdir / "entscheidungen.json", [])
            item = {
                "id": data.get("id") or f"dec-{uuid.uuid4().hex[:6]}",
                "titel": (data.get("titel") or "Offenes Thema").strip()[:140],
                "typ": data.get("typ") if data.get("typ") in ("entscheidung", "aufgabe") else "entscheidung",
                "status": "offen",
                "partner": partner if partner in PARTNERS else "claude",
                "fakten": [str(x).strip()[:220] for x in (data.get("fakten") or []) if str(x).strip()][:5],
                "vorschlag": (data.get("vorschlag") or "").strip()[:300],
                "optionen": data.get("optionen") or [
                    {"id": "freigeben", "label": "✓ Freigeben"},
                    {"id": "spaeter", "label": "Später"},
                ],
                "created": _now_iso(),
                "resolved_at": None,
                "resolution": None,
            }
            decs.insert(0, item)
            self._save_json(pdir / "entscheidungen.json", decs[:50])
            meta["updated"] = _now_iso()
            self._save_json(pdir / "meta.json", meta)
            return item

    def resolve_decision(self, slug: str, dec_id: str, choice: str, note: str = "", partner: str | None = None) -> dict | None:
        with self.lock:
            meta = self.check_access(slug, partner)
            pdir = self._pdir(meta["slug"])
            decs = self._load_json(pdir / "entscheidungen.json", [])
            found = None
            for d in decs:
                if d.get("id") == dec_id:
                    if choice == "reopen":
                        d["status"] = "offen"
                        d["resolved_at"] = None
                        d["resolution"] = None
                    else:
                        d["status"] = "erledigt"
                        d["resolved_at"] = _now_iso()
                        d["resolution"] = (f"{choice}: {note}" if note else choice).strip()[:240]
                    found = d
                    break
            if found:
                self._save_json(pdir / "entscheidungen.json", decs)
                # Also log Sascha's decision into shared kontext.jsonl so all 3 agents know immediately!
                kpath = pdir / "kontext.jsonl"
                ev = {
                    "id": uuid.uuid4().hex[:8],
                    "ts": _now_iso(),
                    "zeit": _now_hm(),
                    "partner": partner or found.get("partner") or "claude",
                    "rolle": "entscheidung",
                    "text": f"Entscheidung zu '{found['titel']}': {found.get('resolution') or 'wieder geöffnet'}",
                    "mood": "bereit",
                }
                with kpath.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                meta["updated"] = _now_iso()
                self._save_json(pdir / "meta.json", meta)
            return found

    # --- Strictly Isolated Agent Right-Hand Views ---
    def get_agent_view(self, slug: str, target_agent: str) -> dict:
        target_agent = target_agent if target_agent in PARTNERS else "claude"
        with self.lock:
            meta = self.check_access(slug, target_agent)
            vpath = self._pdir(meta["slug"]) / "views" / f"{target_agent}.json"
            return self._load_json(
                vpath,
                {
                    "partner": target_agent,
                    "headline": "Was steht an?",
                    "subtitle": f"Interaktive Anzeige von {target_agent.capitalize()}",
                    "blocks": [],
                    "updated_at": _now_iso(),
                },
            )

    def save_agent_view(self, slug: str, target_agent: str, caller_agent: str, view_data: dict) -> dict:
        if target_agent not in PARTNERS:
            raise ValueError("Ungültiger Ziel-Agent")
        if caller_agent != target_agent:
            raise PermissionError(
                f"Isolation verletzt: Agent '{caller_agent}' darf View von '{target_agent}' nicht ändern (nur eigene View erlaubt)."
            )
        with self.lock:
            meta = self.check_access(slug, caller_agent)
            vpath = self._pdir(meta["slug"]) / "views" / f"{target_agent}.json"
            allowed_types = {"decision_card", "task_list", "media_panel", "data_table", "metric_row", "action_bar", "excalidraw_focus", "note", "document_panel"}
            raw_blocks = view_data.get("blocks") if isinstance(view_data.get("blocks"), list) else []
            clean_blocks = []
            for b in raw_blocks[:12]:
                if isinstance(b, dict) and b.get("type") in allowed_types:
                    clean_blocks.append(b)
            out = {
                "partner": target_agent,
                "headline": str(view_data.get("headline") or "Was steht an?")[:100],
                "subtitle": str(view_data.get("subtitle") or "")[:180],
                "blocks": clean_blocks,
                "updated_at": _now_iso(),
            }
            self._save_json(vpath, out)
            return out

    # --- Bidirectional Excalidraw Board ---
    def get_board(self, slug: str, partner: str | None = None) -> dict:
        with self.lock:
            meta = self.check_access(slug, partner)
            bpath = self._pdir(meta["slug"]) / "board.excalidraw.json"
            return self._load_json(
                bpath,
                {"type": "excalidraw", "version": 2, "elements": [], "appState": {"viewBackgroundColor": "#141920"}},
            )

    def save_board(self, slug: str, elements: list, app_state: dict | None = None, actor: str = "sascha") -> dict:
        with self.lock:
            meta = self.check_access(slug, actor if actor in PARTNERS else None)
            pdir = self._pdir(meta["slug"])
            board = {
                "type": "excalidraw",
                "version": 2,
                "source": "claude-os-editorial-gold",
                "elements": elements if isinstance(elements, list) else [],
                "appState": app_state if isinstance(app_state, dict) else {"viewBackgroundColor": "#141920"},
                "updated_by": actor,
                "updated_at": _now_iso(),
            }
            self._save_json(pdir / "board.excalidraw.json", board)
            meta["updated"] = _now_iso()
            self._save_json(pdir / "meta.json", meta)
            return board

    def patch_board(self, slug: str, add_elements: list, remove_ids: list | None = None, actor: str = "claude") -> dict:
        with self.lock:
            meta = self.check_access(slug, actor if actor in PARTNERS else None)
            pdir = self._pdir(meta["slug"])
            bpath = pdir / "board.excalidraw.json"
            board = self._load_json(
                bpath,
                {"type": "excalidraw", "version": 2, "elements": [], "appState": {"viewBackgroundColor": "#141920"}},
            )
            rm = set(remove_ids or [])
            elems = [e for e in (board.get("elements") or []) if e.get("id") not in rm]
            for raw in (add_elements or []):
                if not isinstance(raw, dict):
                    continue
                el = dict(raw)
                el.setdefault("id", f"ag-{uuid.uuid4().hex[:8]}")
                el.setdefault("type", "rectangle")
                el.setdefault("x", 120)
                el.setdefault("y", 120)
                el.setdefault("width", 190)
                el.setdefault("height", 84)
                el.setdefault("strokeColor", "#d4af37")
                el.setdefault("backgroundColor", "#1a2028")
                el.setdefault("textColor", "#f4efe6")
                el.setdefault("author", actor)
                elems.append(el)
            board["elements"] = elems
            board["updated_by"] = actor
            board["updated_at"] = _now_iso()
            self._save_json(bpath, board)
            return board

    def clear_board(self, slug: str, actor: str = "claude") -> dict:
        return self.save_board(slug, [], {"viewBackgroundColor": "#141920"}, actor=actor)

    def summarize_board(self, slug: str, partner: str) -> str:
        board = self.get_board(slug, partner)
        elems = board.get("elements") or []
        if not elems:
            return "Excalidraw-Leinwand ist aktuell leer (Start-Koordinaten z. B. x=80, y=80)."
        # Map bound text elements to container IDs for real Excalidraw JSON
        bound_txt = {}
        for e in elems:
            if e.get("type") == "text" and e.get("containerId"):
                bound_txt[e["containerId"]] = (e.get("text") or "").strip()
        parts = []
        for e in elems[:30]:
            if e.get("isDeleted"):
                continue
            if e.get("type") == "text" and e.get("containerId"):
                continue
            eid = e.get("id", "")
            lbl = (e.get("text") or bound_txt.get(eid) or (e.get("label") or {}).get("text") if isinstance(e.get("label"), dict) else (e.get("text") or bound_txt.get(eid) or "")).strip()
            t = e.get("type", "obj")
            x, y = int(e.get("x") or 0), int(e.get("y") or 0)
            parts.append(f"{t}[id={eid[:8]},x={x},y={y}]" + (f"='{lbl[:40]}'" if lbl else ""))
        return f"Excalidraw-Leinwand ({len(parts)} Elemente): " + "; ".join(parts)

    # --- Complete Prompt Context Builder (100% identical OS-Wissen) ---
    def build_system_prompt(self, slug: str, partner: str) -> str:
        partner = partner if partner in PARTNERS else "claude"
        meta = self.check_access(slug, partner)
        pdir = self._pdir(meta["slug"])
        plan_md = ""
        try:
            plan_md = (pdir / "PROJEKT.md").read_text(encoding="utf-8", errors="ignore")[:1600]
        except Exception:
            pass
        shared_msgs = self.read_shared_context(slug, partner, limit=18)
        decs = [d for d in self.get_decisions(slug, partner) if d.get("status") != "erledigt"][:6]
        board_sum = self.summarize_board(slug, partner)

        ctx_lines = []
        for m in shared_msgs:
            who = "Sascha" if m.get("rolle") == "sascha" else (
                "Entscheidung" if m.get("rolle") == "entscheidung" else str(m.get("partner", "Agent")).capitalize()
            )
            ctx_lines.append(f"[{m.get('zeit', '')} {who}]: {str(m.get('text', ''))[:260]}")

        dec_lines = [f"- {d['titel']} (Vorschlag: {d.get('vorschlag', '')})" for d in decs]
        scope_note = (
            "PRIVATES THEMA (nur du und Sascha — die anderen beiden Agenten sehen nichts davon)."
            if meta.get("scope") == "private"
            else "GEMEINSAMES OS-WISSEN (Claude, Gpee und Antigravity teilen exakt denselben Verlauf und dieselbe Excalidraw-Leinwand)."
        )

        return (
            f"{PARTNER_PERSONAS[partner]}\n\n"
            f"AKTIVES PROJEKT: {meta['titel']} ({scope_note})\n"
            f"PROJEKT-STAND:\n{plan_md}\n\n"
            f"OFFENE ENTSCHEIDUNGEN/AUFGABEN:\n" + ("\n".join(dec_lines) if dec_lines else "- Keine offenen Punkte.") + "\n\n"
            f"AKTUELLE EXCALIDRAW-LEINWAND: {board_sum}\n\n"
            f"GEMEINSAMER UNTERHALTUNGSVERLAUF (alle 3 Partner identisch):\n"
            + ("\n".join(ctx_lines) if ctx_lines else "(noch keine Nachrichten)") + "\n\n"
            "ANTWORT-FORMAT & STRENGE REGELN:\n"
            "1. Beginne JEDE Antwort exakt mit einem Stimmungs-Tag: [mood:bereit], [mood:hoert_zu], [mood:denkt], [mood:arbeitet], [mood:freut_sich] oder [mood:warnung].\n"
            "2. Antworte danach kurz, direkt und natürlich auf Deutsch (1–3 Sätze). Erfinde NIEMALS Slash-Befehle wie '/switch' oder '/context' und behaupte NIEMALS, du hättest etwas geändert, ohne den passenden UI_UPDATE-Block anzuhängen!\n"
            "3. Verfügbare echte UI-Aktionen im Block <<<UI_UPDATE>>>{...}<<<END_UI_UPDATE>>> am Ende:\n"
            "   - Partner komplett wechseln (Avatar + Stimme + Oberfläche): {\"switch_partner\":\"gpee\"} (Werte: claude | gpee | antigravity)\n"
            "   - Auf Excalidraw zeichnen: {\"board_add\":[{\"type\":\"rectangle\",\"x\":100,\"y\":100,\"width\":220,\"height\":80,\"text\":\"Titel\",\"strokeColor\":\"#d4af37\",\"backgroundColor\":\"#1a2028\"}]}\n"
            "   - Excalidraw komplett leeren: {\"board_clear\":true}\n"
            "   - Webseite/Vorschau rechts öffnen: {\"open_url\":{\"title\":\"...\",\"url\":\"...\"}}\n"
            "   Erlaubte Typen in board_add: rectangle, ellipse, diamond, text, arrow.\n"
        )


def parse_agent_reply(raw_text: str) -> tuple[str, str, dict | None]:
    """Extrahiert [mood:...] und optionales <<<UI_UPDATE>>>...<<<END_UI_UPDATE>>> aus der Agenten-Antwort."""
    txt = (raw_text or "").strip()
    mood = "bereit"
    m = re.match(r"^\s*\[mood:([a-z_]+)\]\s*", txt, re.I)
    if m:
        cand = m.group(1).lower()
        if cand in MOODS:
            mood = cand
        txt = txt[m.end():].strip()

    ui_update = None
    um = re.search(r"<<<UI_UPDATE>>>([\s\S]*?)<<<END_UI_UPDATE>>>", txt)
    if um:
        try:
            parsed = json.loads(um.group(1).strip())
            if isinstance(parsed, dict):
                ui_update = parsed
        except Exception:
            pass
        txt = (txt[:um.start()] + txt[um.end():]).strip()

    return mood, txt, ui_update
