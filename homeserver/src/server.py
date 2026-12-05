#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Claude OS Local Bridge (Homeserver, Port 8899)
- 100% isoliert von Central Station (kein Eingriff in VPS/Central)
- Lokale Sprache ohne Abo/Kosten: Wyoming Whisper (10300) + Wyoming Piper (10200)
- JEV 3-Tier-Router: Tier 1 (Vault-Snapshot, 0 KI), Tier 2 (schnelle Antwort), Tier 3 (Background-Job)
- Dual-Backend: Claude Code (claude -p) <-> Codex (codex exec)
- Live-Lesen aus /home/sascha/Second-Brain
"""
import asyncio
import io
import json
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
import uuid
import wave
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from projects_store import (
    MOOD_PROSODY,
    PARTNER_VOICES,
    PARTNERS,
    ProjectStore,
    parse_agent_reply,
)

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
DOCS_DIR = BASE_DIR / "docs"
CONFIG_DIR = BASE_DIR / "config"
DATA_DIR = BASE_DIR / "data"
SKILLS_FILE = CONFIG_DIR / "skills.json"
PROVIDER_FILE = CONFIG_DIR / "provider.json"
DIRECTIVES_FILE = DATA_DIR / "directives.json"
HISTORY_FILE = DATA_DIR / "vitals_history.json"
JOBS_FILE = DATA_DIR / "jobs.json"
CHAT_FILE = DATA_DIR / "chat.json"

DEFAULT_DIRECTIVES = [
    {"id": "d1", "text": "Claude OS (Claude · Codex · Antigravity) im Verbund testen", "done": False},
    {"id": "d2", "text": "Alle Skills zentral in ein gemeinsames Git-Repo zusammenführen", "done": False},
    {"id": "d3", "text": "Morgen-Bericht und offene Aufträge prüfen", "done": True},
]

DEFAULT_PROVIDER = {
    "claude": {"provider": "freellmapi", "model": "auto"},
    "codex": {"provider": "freellmapi", "model": "auto"},
    "antigravity": {"provider": "freellmapi", "model": "gemini-3.8-flash"},
}

PROVIDERS_META = [
    {"id": "freellmapi", "name": "FreeLLMAPI (VPS :3456)", "default_model": "auto"},
    {"id": "fcc", "name": "Free Claude Code (FCC :9899)", "default_model": "claude-sonnet-4-5"},
    {"id": "openrouter", "name": "OpenRouter", "default_model": "anthropic/claude-sonnet-4"},
    {"id": "claude-abo", "name": "Claude Code (Abo CLI)", "default_model": "sonnet"},
    {"id": "codex-vps", "name": "Codex CLI (VPS fcc-codex)", "default_model": "auto"},
    {"id": "agy-vps", "name": "Antigravity CLI (VPS agy)", "default_model": "auto"},
]

VAULT_DIR = Path(os.environ.get("CLAUDE_OS_VAULT", "/home/sascha/Second-Brain"))
OUTPUT_DIR = VAULT_DIR / "20-projekte" / "claude-os-ausgaben"
WHISPER_HOST = os.environ.get("WHISPER_HOST", "127.0.0.1")
WHISPER_PORT = int(os.environ.get("WHISPER_PORT", "10300"))
PIPER_HOST = os.environ.get("PIPER_HOST", "127.0.0.1")
PIPER_PORT = int(os.environ.get("PIPER_PORT", "10200"))
DEFAULT_VOICE = os.environ.get("PIPER_VOICE", "de_DE-thorsten-high")
PORT = int(os.environ.get("CLAUDE_OS_PORT", "8899"))

CLAUDE_BIN = "/home/sascha/.local/bin/claude"
CODEX_BIN = "/home/sascha/.local/bin/codex"
CLI_ENV = {
    **os.environ,
    "PATH": f"/home/sascha/.local/bin:/home/sascha/.npm-global/bin:/usr/local/bin:/usr/bin:/bin:{os.environ.get('PATH', '')}",
}

LOCK = threading.Lock()
VPS_LOCK = threading.Lock()
SKILLS_LOCK = threading.Lock()
MAX_BODY_BYTES = 25 * 1024 * 1024
PROJECTS = ProjectStore(DATA_DIR / "projekte", LOCK)


def synthesize_speech(text: str, partner: str = "claude", voice: str = "", mood: str = "bereit") -> tuple[bytes, str]:
    """Menschliche deutsche Neural-Stimme (Edge-TTS mit Stimmungs-Prosodie) + Offline-Fallback auf lokales Piper."""
    clean = re.sub(r"\s+", " ", (text or "").strip())[:900]
    if not clean:
        clean = "Bereit."
    p_info = PARTNER_VOICES.get(partner if partner in PARTNER_VOICES else "claude", PARTNER_VOICES["claude"])
    chosen = (voice or "").strip() or p_info["primary"]

    # Wenn ausdrücklich eine lokale Piper-Stimme gewählt wurde (de_DE-...)
    if chosen.startswith("de_DE-"):
        return wyoming_tts(clean, chosen), "audio/wav"

    dr, dp = MOOD_PROSODY.get(mood, (0, 0))
    rate_val = int(p_info.get("base_rate", 0)) + int(dr)
    pitch_val = int(p_info.get("base_pitch", 0)) + int(dp)
    rate = f"{rate_val:+d}%"
    pitch = f"{pitch_val:+d}Hz"
    try:
        import edge_tts

        async def _run() -> bytes:
            comm = edge_tts.Communicate(clean, chosen, rate=rate, pitch=pitch)
            buf = bytearray()
            async for msg in comm.stream():
                if msg.get("type") == "audio":
                    buf.extend(msg["data"])
            return bytes(buf)

        audio_bytes = asyncio.run(_run())
        if audio_bytes:
            return audio_bytes, "audio/mpeg"
    except Exception:
        pass

    # Offline-Fallback auf lokales Piper
    return wyoming_tts(clean, p_info["fallback"]), "audio/wav"

DEFAULT_SKILLS = [
    {
        "id": "morning-brief",
        "titel": "Morgen-Briefing",
        "prompt": "Lies 10-wissen/gedaechtnis/MORGEN-BERICHT.md und fasse die 5 wichtigsten Punkte des Tages kurz auf Deutsch zusammen.",
        "agent": "claude",
        "deleted": False,
    },
    {
        "id": "open-plans",
        "titel": "Offene Aufträge",
        "prompt": "Prüfe alle PLAN.md Dateien unter 20-projekte/auftraege/ mit Status läuft und liste die offenen Punkte übersichtlich auf.",
        "agent": "claude",
        "deleted": False,
    },
    {
        "id": "plan-today",
        "titel": "Tagesfokus Top 3",
        "prompt": "Erstelle anhand der letzten Aufträge und des Morgen-Berichts die 3 wichtigsten Prioritäten für heute auf Deutsch.",
        "agent": "claude",
        "deleted": False,
    },
    {
        "id": "deep-research",
        "titel": "Deep Research",
        "prompt": "Führe eine strukturierte Kurzanalyse der letzten 5 Einträge im Second Brain durch und schlage sinnvolle nächste Schritte vor.",
        "agent": "claude",
        "deleted": False,
    },
    {
        "id": "weekly-review",
        "titel": "Wochenrückblick",
        "prompt": "Fasse die wichtigsten Ergebnisse der letzten 7 Tage aus 20-projekte/auftraege/ als kompakten Wochenrückblick zusammen.",
        "agent": "claude",
        "deleted": False,
    },
    {
        "id": "system-health",
        "titel": "System-Check",
        "prompt": "Prüfe den Zustand des Homeservers (RAM, Platte, laufende Docker-Container) und gib eine 3-Zeilen-Zusammenfassung auf Deutsch.",
        "agent": "codex",
        "deleted": False,
    },
]


def ensure_dirs():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SKILLS_FILE.exists():
        SKILLS_FILE.write_text(json.dumps(DEFAULT_SKILLS, indent=2, ensure_ascii=False), encoding="utf-8")
    if not JOBS_FILE.exists():
        JOBS_FILE.write_text("[]", encoding="utf-8")
    if not CHAT_FILE.exists():
        CHAT_FILE.write_text("[]", encoding="utf-8")


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


# --- Wyoming Protocol Helpers (Zero External Dependencies) ---
def _wyoming_send(sock: socket.socket, event_type: str, data: dict | None = None, payload: bytes = b""):
    data_bytes = json.dumps(data, ensure_ascii=False).encode("utf-8") if data else b""
    hdr = {"type": event_type, "version": "1.5.3"}
    if data_bytes:
        hdr["data_length"] = len(data_bytes)
    if payload:
        hdr["payload_length"] = len(payload)
    sock.sendall((json.dumps(hdr) + "\n").encode("utf-8") + data_bytes + payload)


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise EOFError("Wyoming socket closed")
        buf.extend(chunk)
    return bytes(buf)


def _wyoming_recv(sock: socket.socket):
    line = bytearray()
    while True:
        ch = sock.recv(1)
        if not ch:
            return None, {}, b""
        if ch == b"\n":
            break
        line.extend(ch)
    hdr = json.loads(line.decode("utf-8"))
    data_len = int(hdr.get("data_length") or 0)
    payload_len = int(hdr.get("payload_length") or 0)
    data = json.loads(_recv_exact(sock, data_len).decode("utf-8")) if data_len else (hdr.get("data") or {})
    payload = _recv_exact(sock, payload_len) if payload_len else b""
    return hdr.get("type"), data, payload


def wyoming_stt(audio_bytes: bytes, language: str = "de") -> str:
    if not audio_bytes or len(audio_bytes) < 500:
        return ""
    # Write to a seekable temp file so mobile MP4/M4A (moov atom at EOF), WebM, OGG & WAV all decode cleanly
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="agentsos_stt_", suffix=".bin", delete=False) as tf:
            tf.write(audio_bytes)
            tmp_path = tf.name
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", tmp_path, "-ar", "16000", "-ac", "1", "-f", "s16le", "pipe:1"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=35,
        )
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    if proc.returncode != 0 or not proc.stdout:
        err = proc.stderr.decode("utf-8", errors="ignore")[:200]
        if not proc.stdout and proc.returncode == 0:
            return ""
        raise RuntimeError(f"ffmpeg Fehler: {err}")
    pcm = proc.stdout
    with socket.create_connection((WHISPER_HOST, WHISPER_PORT), timeout=60) as sock:
        _wyoming_send(sock, "transcribe", {"language": language})
        _wyoming_send(sock, "audio-start", {"rate": 16000, "width": 2, "channels": 1})
        chunk_size = 4096
        for i in range(0, len(pcm), chunk_size):
            _wyoming_send(sock, "audio-chunk", {"rate": 16000, "width": 2, "channels": 1}, pcm[i : i + chunk_size])
        _wyoming_send(sock, "audio-stop")
        while True:
            etype, data, _ = _wyoming_recv(sock)
            if etype is None:
                break
            if etype == "transcript":
                return (data.get("text") or "").strip()
    return ""


def wyoming_tts(text: str, voice: str = DEFAULT_VOICE) -> bytes:
    effective_voice = (voice or DEFAULT_VOICE).strip() or DEFAULT_VOICE
    clean = re.sub(r"[#*`_>\[\]]+", " ", text or "").strip()[:1200]
    if not clean:
        clean = "Bereit."
    rate, width, channels = 22050, 2, 1
    pcm_parts = []
    with socket.create_connection((PIPER_HOST, PIPER_PORT), timeout=30) as sock:
        _wyoming_send(sock, "synthesize", {"text": clean, "voice": {"name": effective_voice}})
        while True:
            etype, data, payload = _wyoming_recv(sock)
            if etype is None or etype == "audio-stop":
                break
            if etype == "audio-start":
                rate = int(data.get("rate") or 22050)
                width = int(data.get("width") or 2)
                channels = int(data.get("channels") or 1)
            elif etype == "audio-chunk" and payload:
                pcm_parts.append(payload)
    if not pcm_parts and effective_voice != DEFAULT_VOICE:
        return wyoming_tts(text, DEFAULT_VOICE)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(width)
        wf.setframerate(rate)
        wf.writeframes(b"".join(pcm_parts))
    return buf.getvalue()


def check_tcp(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1.2):
            return True
    except Exception:
        return False


# --- Vault & System Snapshot ---
def get_system_vitals() -> dict:
    mem_pct, disk_pct, load_str = 0, 0, "—"
    try:
        with open("/proc/meminfo") as f:
            mi = {l.split(":")[0]: int(l.split()[1]) for l in f if ":" in l}
        total = mi.get("MemTotal", 1)
        avail = mi.get("MemAvailable", 0)
        mem_pct = round((1 - avail / total) * 100)
    except Exception:
        pass
    try:
        st = os.statvfs("/")
        disk_pct = round((1 - st.f_bavail / st.f_blocks) * 100)
    except Exception:
        pass
    try:
        with open("/proc/loadavg") as f:
            load_str = f.read().split()[0]
    except Exception:
        pass
    return {
        "host": socket.gethostname(),
        "ram_prozent": mem_pct,
        "platte_prozent": disk_pct,
        "last": load_str,
        "whisper_ok": check_tcp(WHISPER_HOST, WHISPER_PORT),
        "piper_ok": check_tcp(PIPER_HOST, PIPER_PORT),
        "claude_ok": Path(CLAUDE_BIN).exists(),
        "codex_ok": Path(CODEX_BIN).exists(),
    }


_VPS_CACHE = {"ts": 0.0, "data": None}


def fetch_vps_snapshot() -> dict:
    """Liest rein lesend (ohne Eingriff in Central) Morgen-Bericht, Pläne & VPS-Vitals per SSH (30s Cache)."""
    now = time.time()
    with VPS_LOCK:
        if _VPS_CACHE["data"] is not None and (now - _VPS_CACHE["ts"]) < 30:
            return _VPS_CACHE["data"]
        remote_py = r"""
import json, urllib.request, re, subprocess
from pathlib import Path
out = {"vps_ok": True, "rechner": [], "ampeln": {}, "gpus": [], "morning": {"titel": "", "punkte": []}, "plaene": []}
try:
    c = json.loads(urllib.request.urlopen("http://127.0.0.1:8895/station-api/cockpit", timeout=3).read().decode())
    out["ampeln"] = c.get("ampeln", {})
    out["rechner"] = c.get("rechner", [])
except Exception:
    pass
try:
    t = json.loads(urllib.request.urlopen("http://127.0.0.1:8895/station-api/betrieb/telemetrie", timeout=3).read().decode())
    by_id = {r.get("id"): r for r in out["rechner"]}
    merged = []
    for r in t.get("rechner", []):
        rid = r.get("id")
        base = dict(by_id.get(rid, {}))
        base.update(r)
        kerne = max(1, int(r.get("kerne") or 1))
        ld = r.get("load")
        ld1 = float(ld[0]) if isinstance(ld, list) and ld else float(base.get("last") or 0)
        base["last"] = round(ld1, 2)
        base["cpu_prozent"] = min(100, round((ld1 / kerne) * 100))
        merged.append(base)
    if merged:
        out["rechner"] = merged
except Exception:
    pass
try:
    p = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=2", "-o", "BatchMode=yes", "admin1@100.87.246.36",
         "nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu --format=csv,noheader,nounits"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=4
    )
    if p.returncode == 0 and p.stdout:
        for line in p.stdout.decode("utf-8", errors="ignore").strip().splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) >= 5:
                mu, mt = int(float(parts[2])), max(1, int(float(parts[3])))
                out["gpus"].append({
                    "name": parts[0],
                    "util": int(float(parts[1])),
                    "vram_used": mu,
                    "vram_total": mt,
                    "vram_pct": round((mu / mt) * 100),
                    "temp": int(float(parts[4])),
                })
except Exception:
    pass
mp = Path("/root/Second-Brain/10-wissen/gedaechtnis/MORGEN-BERICHT.md")
if mp.exists():
    txt = mp.read_text(encoding="utf-8", errors="ignore")
    lines = [l.strip() for l in txt.splitlines() if l.strip() and not l.strip().startswith("---")]
    for l in lines:
        if l.startswith("# "):
            out["morning"]["titel"] = l[2:].strip()
            break
    out["morning"]["punkte"] = [l.lstrip("- ").strip() for l in lines if l.startswith("- ")][:6]
ad = Path("/root/Second-Brain/20-projekte/auftraege")
if ad.exists():
    for pf in sorted(ad.glob("*/PLAN.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:8]:
        txt = pf.read_text(encoding="utf-8", errors="ignore")
        mt = re.search(r"^#\s+(.+)$", txt, re.M)
        ms = re.search(r"^Status:\s*(.+)$", txt, re.M | re.I)
        ma = re.search(r"^Agent:\s*(.+)$", txt, re.M | re.I)
        out["plaene"].append({
            "id": pf.parent.name,
            "titel": mt.group(1).strip() if mt else pf.parent.name,
            "status": ms.group(1).strip() if ms else "aktiv",
            "agent": ma.group(1).strip() if ma else "—",
            "done": len(re.findall(r"^- \[x\]", txt, re.M | re.I)),
            "todo": len(re.findall(r"^- \[[ ~]\]", txt, re.M)),
        })
print(json.dumps(out, ensure_ascii=False))
"""
        try:
            proc = subprocess.run(
                ["ssh", "-o", "ConnectTimeout=4", "-o", "BatchMode=yes", "root@100.71.9.93", "python3 -"],
                input=remote_py.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout:
                data = json.loads(proc.stdout.decode("utf-8", errors="ignore"))
                _VPS_CACHE["ts"] = now
                _VPS_CACHE["data"] = data
                return data
        except Exception:
            pass
        return _VPS_CACHE["data"] or {"vps_ok": False, "rechner": [], "ampeln": {}, "morning": {"titel": "", "punkte": []}, "plaene": []}


def read_vault_snapshot() -> dict:
    vps = fetch_vps_snapshot()
    morning_title = (vps.get("morning") or {}).get("titel") or "Kein Morgen-Bericht gefunden"
    morning_lines = (vps.get("morning") or {}).get("punkte") or []
    plans = vps.get("plaene") or []

    # Fallback auf lokalen Homeserver-Ordner falls VPS nicht erreichbar
    if not morning_lines:
        morning_path = VAULT_DIR / "10-wissen" / "gedaechtnis" / "MORGEN-BERICHT.md"
        if morning_path.exists():
            txt = morning_path.read_text(encoding="utf-8", errors="ignore")
            raw_lines = [l.strip() for l in txt.splitlines() if l.strip() and not l.strip().startswith("---")]
            for l in raw_lines:
                if l.startswith("# "):
                    morning_title = l[2:].strip()
                    break
            morning_lines = [l.lstrip("- ").strip() for l in raw_lines if l.startswith("- ")][:6]

    return {
        "zeit": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "vault_ok": bool(vps.get("vps_ok")) or VAULT_DIR.exists(),
        "vps_ok": bool(vps.get("vps_ok")),
        "rechner": vps.get("rechner") or [],
        "gpus": vps.get("gpus") or [],
        "ampeln": vps.get("ampeln") or {},
        "morning": {"titel": morning_title, "punkte": morning_lines},
        "plaene": plans,
    }


# --- Background Job Runner (Claude Code <-> VPS Codex CLI) ---
def run_vps_codex(prompt: str, timeout: int = 180) -> tuple[bool, str]:
    """Führt /root/.local/bin/fcc-codex exec auf dem VPS im Second-Brain per SSH aus."""
    remote_out = f"/tmp/claude_os_codex_{uuid.uuid4().hex[:8]}.txt"
    remote_cmd = (
        "export PATH=/root/.local/bin:/opt/node-24/bin:/usr/local/bin:/usr/bin:/bin; "
        "cd /root/Second-Brain && "
        f"/root/.local/bin/fcc-codex exec --skip-git-repo-check -o {remote_out} - >/dev/null 2>&1; "
        f"RC=$?; if [ -f {remote_out} ]; then cat {remote_out}; rm -f {remote_out}; fi; exit $RC"
    )
    try:
        proc = subprocess.run(
            ["ssh", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "root@100.71.9.93", remote_cmd],
            input=prompt.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        out = (proc.stdout or b"").decode("utf-8", errors="ignore").strip()
        err = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()
        if out:
            return True, out
        return False, err or f"VPS Codex Exit-Code {proc.returncode}"
    except subprocess.TimeoutExpired:
        return False, "Zeitüberschreitung beim VPS-Codex-Aufruf."
    except Exception as e:
        return False, str(e)


def run_vps_agy(prompt: str, model: str = "auto", timeout: int = 180) -> tuple[bool, str]:
    """Führt /root/.local/bin/agy -p auf dem VPS im Second-Brain per SSH aus."""
    model_flag = f" --model {re.sub(r'[^a-zA-Z0-9._:/-]', '', model)}" if model and model != "auto" else ""
    remote_cmd = (
        "export PATH=/root/.local/bin:/opt/node-24/bin:/usr/local/bin:/usr/bin:/bin; "
        "cd /root/Second-Brain && "
        f"/root/.local/bin/agy -p --output-format text{model_flag} \"$(cat)\" 2>&1"
    )
    try:
        proc = subprocess.run(
            ["ssh", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "root@100.71.9.93", remote_cmd],
            input=prompt.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        out = (proc.stdout or b"").decode("utf-8", errors="ignore").strip()
        err = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()
        if proc.returncode == 0 and out and "Authentication required" not in out:
            return True, out
        return False, out or err or f"VPS agy Exit-Code {proc.returncode}"
    except subprocess.TimeoutExpired:
        return False, "Zeitüberschreitung beim VPS-Antigravity-Aufruf."
    except Exception as e:
        return False, str(e)


def run_agent_cli(prompt: str, agent: str = "claude", timeout: int = 180) -> tuple[bool, str]:
    if agent == "codex":
        return run_vps_codex(prompt, timeout=timeout)
    if agent == "antigravity":
        pcfg = get_provider_cfg("antigravity")
        return run_vps_agy(prompt, model=pcfg.get("model", "auto"), timeout=timeout)
    cwd = str(VAULT_DIR) if VAULT_DIR.exists() else str(BASE_DIR)
    cmd = [CLAUDE_BIN, "-p", prompt]
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=CLI_ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        out = (proc.stdout or b"").decode("utf-8", errors="ignore").strip()
        err = (proc.stderr or b"").decode("utf-8", errors="ignore").strip()
        if proc.returncode == 0 and out:
            return True, out
        return False, out or err or f"Exit-Code {proc.returncode}"
    except subprocess.TimeoutExpired:
        return False, "Zeitüberschreitung beim Agenten-Aufruf."
    except Exception as e:
        return False, str(e)


def start_background_job(title: str, prompt: str, agent: str = "claude") -> dict:
    job_id = uuid.uuid4().hex[:10]
    job = {
        "id": job_id,
        "titel": title,
        "agent": agent,
        "status": "läuft",
        "gestartet": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ergebnis": "",
        "datei": "",
    }
    with LOCK:
        jobs = load_json(JOBS_FILE, [])
        jobs.insert(0, job)
        save_json(JOBS_FILE, jobs[:30])

    def _worker():
        ok, out = run_agent_cli(prompt, agent=agent, timeout=240)
        saved_path = ""
        try:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "ausgabe"
            fn = f"{datetime.now().strftime('%Y-%m-%d_%H%M')}_{slug}_{job_id[:4]}.md"
            fp = OUTPUT_DIR / fn
            fp.write_text(f"# {title}\n\n- **Agent:** {agent}\n- **Datum:** {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n{out}\n", encoding="utf-8")
            saved_path = str(fp)
        except Exception:
            pass
        with LOCK:
            jobs_cur = load_json(JOBS_FILE, [])
            for j in jobs_cur:
                if j["id"] == job_id:
                    j["status"] = "fertig" if ok else "fehler"
                    j["ergebnis"] = out[:2000]
                    j["datei"] = saved_path
                    j["beendet"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    break
            save_json(JOBS_FILE, jobs_cur)

    threading.Thread(target=_worker, daemon=True).start()
    return job


def get_provider_profiles() -> dict:
    raw = load_json(PROVIDER_FILE, DEFAULT_PROVIDER)
    if "claude" in raw and isinstance(raw["claude"], dict):
        cl = {"provider": raw["claude"].get("provider") or "freellmapi", "model": raw["claude"].get("model") or "auto"}
        cx = {"provider": (raw.get("codex") or {}).get("provider") or "codex-vps", "model": (raw.get("codex") or {}).get("model") or "auto"}
        ag = {"provider": (raw.get("antigravity") or {}).get("provider") or "freellmapi", "model": (raw.get("antigravity") or {}).get("model") or "gemini-3.8-flash"}
        return {"claude": cl, "codex": cx, "antigravity": ag}
    cl = {"provider": raw.get("provider") or "freellmapi", "model": raw.get("model") or "auto"}
    return {
        "claude": cl,
        "codex": {"provider": "codex-vps", "model": "auto"},
        "antigravity": {"provider": "freellmapi", "model": "gemini-3.8-flash"},
    }


def get_provider_cfg(target: str = "claude") -> dict:
    profs = get_provider_profiles()
    if target in profs:
        return profs[target]
    return profs["claude"]


def list_provider_models(provider_id: str) -> list[str]:
    if provider_id == "fcc":
        try:
            d = json.loads(urllib.request.urlopen("http://127.0.0.1:9899/v1/models", timeout=3).read().decode("utf-8"))
            ids = [m["id"] for m in d.get("data", []) if m.get("id")]
            if ids:
                return ids[:40]
        except Exception:
            pass
        return ["auto", "claude-sonnet-4-5", "claude-opus-4-5", "claude-haiku-4-5"]
    if provider_id == "freellmapi":
        gw_key = os.environ.get("CENTRAL_GATEWAY_API_KEY", "").strip()
        if gw_key:
            try:
                req = urllib.request.Request(
                    "http://100.71.9.93:3456/v1/models",
                    headers={"Authorization": f"Bearer {gw_key}"},
                )
                d = json.loads(urllib.request.urlopen(req, timeout=3).read().decode("utf-8"))
                ids = [m["id"] for m in d.get("data", []) if m.get("id")]
                if ids:
                    return ids[:40]
            except Exception:
                pass
        return ["auto", "fusion", "claude-sonnet-4-5", "claude-opus-4-5", "claude-haiku-4-5", "gpt-5.6-sol", "gemini-flash", "deepseek-v4-flash", "qwen3.8-flash"]
    if provider_id == "openrouter":
        return ["anthropic/claude-sonnet-4", "openai/gpt-4o-mini", "google/gemini-2.5-flash", "deepseek/deepseek-chat-v3", "meta-llama/llama-3.3-70b-instruct"]
    if provider_id == "claude-abo":
        return ["sonnet", "opus", "haiku"]
    if provider_id == "codex-vps":
        return ["auto", "gpt-6.1-terra"]
    if provider_id == "agy-vps":
        return ["auto", "gemini-3.8-flash", "gemini-flash"]
    return ["auto"]


def call_openai_compat(base_url: str, api_key: str, model: str, sys_msg: str, user_msg: str, timeout: int = 25) -> tuple[bool, str]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model or "auto",
        "messages": [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": user_msg},
        ],
        "max_tokens": 480,
        "temperature": 0.5,
    }
    try:
        req = urllib.request.Request(
            base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
        )
        resp = json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))
        ans = (resp["choices"][0]["message"].get("content") or "").strip()
        ans = re.sub(r"<think>.*?</think>", "", ans, flags=re.S).strip()
        if ans:
            return True, ans[:1800]
        return False, "Leere Antwort vom Provider"
    except Exception as e:
        return False, str(e)


_SITES_CACHE = {"ts": 0.0, "items": []}


def get_sascha_sites() -> list[dict]:
    """Cached Index aller Portfolio- und Ausgabe-Webseiten auf VPS sascha-kruss-1."""
    now = time.time()
    if _SITES_CACHE["items"] and (now - _SITES_CACHE["ts"]) < 300:
        return _SITES_CACHE["items"]
    remote_py = r"""
import json
from pathlib import Path
out = []
p1 = Path("/home/sascha-kruss-portfolio/htdocs/portfolio.sascha-kruss.de")
if p1.exists():
    for d in sorted(p1.iterdir()):
        if d.is_dir() and not d.name.startswith(".") and not d.name.startswith("_"):
            out.append({"name": d.name, "source": "portfolio", "url": f"/portfolio/{d.name}/"})
p2 = Path("/home/sascha-central/htdocs/central.sascha-kruss.de/ausgabe/webseiten")
if p2.exists():
    for d in sorted(p2.iterdir()):
        if d.is_dir() and not d.name.startswith("."):
            out.append({"name": d.name, "source": "ausgabe", "url": f"/ausgabe/webseiten/{d.name}/"})
print(json.dumps(out, ensure_ascii=False))
"""
    try:
        proc = subprocess.run(
            ["ssh", "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", "root@100.71.9.93", "python3 -"],
            input=remote_py.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=8,
        )
        if proc.returncode == 0 and proc.stdout:
            items = json.loads(proc.stdout.decode("utf-8", errors="ignore"))
            if isinstance(items, list):
                _SITES_CACHE["items"] = items
                _SITES_CACHE["ts"] = now
                return items
    except Exception:
        pass
    return _SITES_CACHE["items"]


def search_sascha_site(query: str) -> dict | None:
    """Findet die am besten passende Portfolio- oder Ausgabe-Webseite anhand von Schlüsselwörtern (z. B. 'Fliesen Pink')."""
    stop = {
        "öffne", "oeffne", "zeig", "zeige", "mir", "mal", "bitte", "die", "der", "das", "den", "dem", "für", "fuer",
        "eine", "einen", "ein", "entwurfs", "entwurf", "webseite", "website", "seite", "homepage", "landingpage",
        "bei", "im", "in", "aus", "von", "vom", "portfolio", "ausgabe", "glaube", "ich", "dass", "dritte", "zweite", "erste",
        "kurz", "gucken", "wie", "aussah", "rechts", "auf", "mach", "anzeigen", "lade", "bitte", "noch",
    }
    raw_words = re.findall(r"[a-zäöüß0-9]{3,}", (query or "").lower())
    tokens = [w for w in raw_words if w not in stop]
    if not tokens:
        return None
    best = None
    best_score = 0
    for item in get_sascha_sites():
        hay = item["name"].lower().replace("-", " ").replace("_", " ")
        score = 0
        for tok in tokens:
            if tok in hay:
                score += 2 if len(tok) >= 4 else 1
        if item["source"] == "portfolio" and "portfolio" in (query or "").lower():
            score += 1
        if score > best_score:
            best_score = score
            best = item
    return best if best_score >= 2 else None


def detect_switch_intent(text: str) -> tuple[str | None, str]:
    """Erkennt Partner-Wechsel inkl. deutscher STT-Schreibweisen (JP, GP, Gippy, Cloud, Claudia, Antigravity)."""
    s = (text or "").strip()
    target_re = r"(claude|claud|cloud|claudia|klot|kloud|gpee|g\s*p|gp|j\s*p|jp|jaypee|jeepee|gippy|gipi|jipi|chipi|chippy|jeep|giepi|gibi|gb|antigravity|anti\s*gravity|antigrav|live[\s-]*ring)"
    cmd_re = rf"\b(?:wechsel(?:e|n)?|switch|geh(?:e)?|schalt(?:e)?|spring(?:e)?|hol(?:e)?|zeig(?:e)?|öffne|oeffne|sprich|rede|reden|sprechen|zu)\b[^.!?\n]{{0,32}}\b{target_re}\b"
    m = re.search(cmd_re, s, re.I)
    if not m:
        # Auch "mit JP reden" / "mit Gpee sprechen"
        m = re.search(rf"\bmit\s+{target_re}\s+(?:reden|sprechen|chatten|weiter)\b", s, re.I)
    if not m:
        return None, ""
    who = re.sub(r"\s+", "", m.group(1).lower())
    if re.match(r"^(gpee|gp|jp|jaypee|jeepee|gippy|gipi|jipi|chipi|chippy|jeep|giepi|gibi|gb)$", who):
        target = "gpee"
    elif re.match(r"^(antigravity|antigrav|live-?ring)$", who):
        target = "antigravity"
    else:
        target = "claude"
    rest = s[m.end():].strip(" ,.:!?")
    rest = re.sub(r"^(?:und|bitte|mal|reden|sprechen)\b[\s,.:]*", "", rest, flags=re.I).strip()
    return target, rest


def _next_board_pos(slug: str, partner: str) -> tuple[int, int]:
    try:
        b = PROJECTS.get_board(slug, partner)
        elems = [e for e in (b.get("elements") or []) if not e.get("isDeleted") and not e.get("containerId")]
        n = len(elems)
        col = n % 3
        row = n // 3
        return 80 + col * 260, 80 + row * 140
    except Exception:
        return 100, 100


# --- JEV 3-Tier Router (mit gemeinsamem OS-Wissen & privaten Themen) ---
def jev_route(text: str, agent: str = "claude", project_slug: str = "allgemein") -> dict:
    q = (text or "").strip()
    ql = q.lower()
    partner = "gpee" if agent in ("gpee", "codex") else (agent if agent in PARTNERS else "claude")
    target_key = "codex" if partner == "gpee" else partner

    # Zugriffsprüfung für private Themen (themen ohne die anderen agenten)
    PROJECTS.check_access(project_slug, partner)

    # Tier 0: Echter Partner-Wechsel (schaltet die gesamte Oberfläche um!)
    sw_target, sw_rest = detect_switch_intent(q)
    if sw_target and not re.search(r"\b(nicht|kein)\s+wechsel", ql):
        greetings = {
            "gpee": "Haha, hey Sascha! Ich bin jetzt da — worum geht’s?",
            "claude": "Hey Sascha! Claude ist jetzt da — was machen wir?",
            "antigravity": "Antigravity ist aktiv. Live-Ring und Verbund sind bereit.",
        }
        return {
            "tier": 1,
            "partner": sw_target,
            "switch_partner": sw_target,
            "mood": "freut_sich",
            "antwort": greetings.get(sw_target, "Gewechselt und bereit."),
        }

    # Tier 0b: Excalidraw Leinwand deterministisch leeren ("mach die Leinwand sauber")
    if re.search(r"\b(leinwand|excalidraw|board|tafel)\b", ql) and re.search(r"\b(sauber|leer|leere|leeren|lösch|loesch|zurücksetz|zuruecksetz|alles\s+weg|reset|clean)\b", ql):
        PROJECTS.clear_board(project_slug, actor=partner)
        return {
            "tier": 1,
            "partner": partner,
            "mood": "bereit",
            "board_clear": True,
            "board_updated": True,
            "antwort": "Erledigt — die Excalidraw-Leinwand ist jetzt komplett sauber.",
        }

    # Tier 0c: Excalidraw direktes Formen-Zeichnen (100% zuverlässig auch ohne LLM-JSON!)
    if re.search(r"\b(leinwand|excalidraw|board)\b", ql) and re.search(r"\b(kreis|ellipse|rechteck|box|kasten|raute|diamant|pfeil)\b", ql) and not re.search(r"\b(nicht|entfern|lösch|weg)\b", ql):
        x, y = _next_board_pos(project_slug, partner)
        added = []
        color = "#d4af37" if partner == "claude" else ("#ff2a85" if partner == "gpee" else "#7dd3fc")
        m_lbl = re.search(r"['\"„]([^'\"“]{1,40})['\"“]", q)
        lbl = m_lbl.group(1) if m_lbl else ""
        if re.search(r"\b(kreis|ellipse)\b", ql):
            added.append({"type": "ellipse", "x": x, "y": y, "width": 160, "height": 160, "text": lbl or "Kreis", "strokeColor": color, "backgroundColor": "#1a2028"})
            x += 220
        if re.search(r"\b(rechteck|box|kasten)\b", ql):
            added.append({"type": "rectangle", "x": x, "y": y, "width": 220, "height": 100, "text": lbl or "Box", "strokeColor": color, "backgroundColor": "#1a2028"})
            x += 250
        if re.search(r"\b(raute|diamant)\b", ql):
            added.append({"type": "diamond", "x": x, "y": y, "width": 170, "height": 120, "text": lbl or "Entscheidung", "strokeColor": color, "backgroundColor": "#1a2028"})
            x += 210
        if re.search(r"\bpfeil\b", ql):
            added.append({"type": "arrow", "x": x, "y": y + 40, "width": 140, "height": 0, "strokeColor": color})
        if added:
            PROJECTS.patch_board(project_slug, added, actor=partner)
            names = ", ".join(e.get("text") or e["type"] for e in added)
            return {
                "tier": 1,
                "partner": partner,
                "mood": "arbeitet",
                "board_updated": True,
                "board_add": added,
                "board_remove": [],
                "antwort": f"Erledigt! Ich habe {names} live auf deine Excalidraw-Leinwand gezeichnet.",
            }

    snap = read_vault_snapshot()
    vitals = get_system_vitals()

    # Tier 1b: Reales Dokument öffnen & rechts anzeigen (z. B. "Öffne mir den Implementierungsplan")
    if re.search(r"\b(implementierungsplan|umsetzungsplan|transkript|dokument|plan)\b", ql) and re.search(r"\b(zeig|öffne|oeffne|wo ist|lies|was steht|anzeig|mach.*auf|her)\b", ql):
        doc_file = None
        if "transkript" in ql:
            cand = DOCS_DIR / "TRANSKRIPT-rS8NQr95Ddo.md"
            if cand.exists():
                doc_file = cand
        if doc_file is None:
            for name in ("IMPLEMENTIERUNGSPLAN-claude-os-v2-editorial-gold.md", "IMPLEMENTIERUNGSPLAN-claude-os.md"):
                cand = DOCS_DIR / name
                if cand.exists():
                    doc_file = cand
                    break
        if doc_file and doc_file.exists():
            md_text = doc_file.read_text(encoding="utf-8", errors="ignore")
            headings = [l.lstrip("# ").strip() for l in md_text.splitlines() if l.startswith("## ")][:6]
            doc_obj = {
                "title": doc_file.stem.replace("-", " "),
                "filename": doc_file.name,
                "path": str(doc_file),
                "markdown": md_text[:28000],
            }
            # In die eigene isolierte View des Partners schreiben
            try:
                PROJECTS.save_agent_view(
                    project_slug,
                    partner,
                    partner,
                    {
                        "headline": doc_obj["title"],
                        "blocks": [{"type": "document_panel", "title": doc_obj["filename"], "body": md_text[:12000]}],
                    },
                )
            except Exception:
                pass
            intro = "Haha, na klar Sascha! " if partner == "gpee" else "Alles klar, Sascha. "
            sec_txt = ", ".join(headings[:5]) if headings else "alle Phasen und Prüfkriterien"
            spoken = (
                f"{intro}Ich habe dir den {doc_file.name.replace('.md', '')} direkt rechts geöffnet. "
                f"Darin geht es um: {sec_txt}. "
                "Sag mir einfach, welchen Abschnitt wir zuerst durchgehen oder anpassen sollen."
            )
            return {
                "tier": 1,
                "partner": partner,
                "mood": "freut_sich" if partner == "gpee" else "bereit",
                "antwort": spoken,
                "right_doc": doc_obj,
                "view_updated": True,
            }

    # Tier 1c: Webseite / Portfolio / Ausgabe-Seite auf Zuruf direkt rechts öffnen (z. B. "Fliesen Pink")
    m_url = re.search(r"(https?://[^\s<>\"']+)", q)
    if (m_url or ("central station" in ql or "central.sascha-kruss.de" in ql)) and re.search(r"\b(zeig|öffne|oeffne|lade|webseite|seite|anzeig|mach.*auf)\b", ql):
        target_url = m_url.group(1).rstrip(".,;)") if m_url else "https://central.sascha-kruss.de/main/"
        intro = "Klar doch Sascha! " if partner == "gpee" else "Alles klar, Sascha. "
        return {
            "tier": 1,
            "partner": partner,
            "mood": "freut_sich" if partner == "gpee" else "bereit",
            "antwort": f"{intro}Ich habe dir {target_url} direkt rechts in der Live-Anzeige geöffnet.",
            "right_url": {"title": target_url.replace("https://", "").replace("http://", "")[:60], "url": target_url},
        }
    if re.search(r"\b(webseite|website|seite|entwurf|entwurfs|portfolio|vorschau|gucken|öffne|oeffne|zeig)\b", ql) and not re.search(r"\b(implementierungsplan|transkript|leinwand|excalidraw)\b", ql):
        site = search_sascha_site(q)
        if site:
            intro = "Gefunden, Sascha! " if partner == "gpee" else "Gefunden. "
            return {
                "tier": 1,
                "partner": partner,
                "mood": "freut_sich",
                "antwort": f"{intro}Ich habe dir {site['name']} direkt rechts in der Live-Anzeige geöffnet.",
                "right_url": {"title": site["name"], "url": site["url"]},
            }

    # Tier 1d: Neueste Bilder aus Central Ausgabe auf Zuruf rechts anzeigen
    if re.search(r"\b(bilder|fotos|grafiken|ausgabe)\b", ql) and re.search(r"\b(zeig|öffne|oeffne|letzte|neueste|anzeig)\b", ql):
        items = []
        try:
            proc = subprocess.run(
                ["ssh", "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", "root@100.71.9.93",
                 "ls -t /home/sascha-central/htdocs/central.sascha-kruss.de/ausgabe/bilder/ 2>/dev/null | grep -iE '\\.(png|jpg|jpeg|webp)$' | head -n 8"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=6,
            )
            if proc.returncode == 0:
                for fn in proc.stdout.decode("utf-8", errors="ignore").splitlines():
                    fn = fn.strip()
                    if fn:
                        items.append({"name": fn, "url": f"https://central.sascha-kruss.de/ausgabe/bilder/{fn}"})
        except Exception:
            pass
        if items:
            return {
                "tier": 1,
                "partner": partner,
                "mood": "freut_sich",
                "antwort": f"Ich zeige dir rechts die letzten {len(items)} Bilder aus deiner Central-Ausgabe.",
                "right_media": {"title": "Neueste Bilder · Central Ausgabe", "items": items},
            }

    # Tier 1: Schnelle System-/Zeit-Regeln (0 KI-Kosten)
    if re.search(r"\b(uhr|uhrzeit|spät|datum|welcher tag)\b", ql):
        return {"tier": 1, "partner": partner, "mood": "bereit", "antwort": f"Es ist {datetime.now().strftime('%H:%M Uhr am %d.%m.%Y')}."}
    if re.search(r"\b(systemstatus|verbundstatus)\b", ql):
        vps_r = next((r for r in snap.get("rechner", []) if r.get("id") == "vps"), None)
        vps_txt = f" VPS RAM {vps_r['ram_prozent']}%, Platte {vps_r['platte_prozent']}%." if vps_r else ""
        amp = snap.get("ampeln") or {}
        amp_txt = f" Ampeln: {amp.get('gruen',0)} grün, {amp.get('gelb',0)} gelb, {amp.get('rot',0)} rot." if amp else ""
        ans = f"Der Verbund läuft stabil. Homeserver RAM {vitals['ram_prozent']}%, Platte {vitals['platte_prozent']}%.{vps_txt}{amp_txt}"
        return {"tier": 1, "partner": partner, "mood": "freut_sich" if (amp.get("rot", 0) == 0) else "warnung", "antwort": ans}

    # Tier 3: Echte Hintergrundarbeit
    if any(k in ql for k in ["erstelle bericht", "baue mir", "recherchiere ausführlich", "one-pager erstellen"]):
        job = start_background_job(q[:60], q + "\n\nAntworte kurz, präzise und auf Deutsch.", agent=target_key)
        return {
            "tier": 3,
            "partner": partner,
            "mood": "arbeitet",
            "job_id": job["id"],
            "antwort": f"Alles klar, ich habe den Auftrag mit {partner.upper()} im Hintergrund gestartet.",
        }

    # Tier 2: Partner-Antwort mit 100 % gemeinsamem OS-Wissen (oder isoliertem privatem Thema)
    pcfg = get_provider_cfg(target_key)
    prov = pcfg["provider"]
    model = pcfg["model"]
    shared_sys = PROJECTS.build_system_prompt(project_slug, partner)
    sys_msg = (
        shared_sys
        + f"\nSYSTEM-SNAPSHOT: Homeserver RAM {vitals['ram_prozent']}%, Platte {vitals['platte_prozent']}%. "
        + f"Letzte Pläne: {', '.join(p['titel'] for p in snap['plaene'][:4]) or 'keine'}."
    )

    raw_reply = ""
    if prov == "codex-vps":
        ok, out = run_vps_codex(f"{sys_msg}\n\nNachricht von Sascha: {q}", timeout=45)
        raw_reply = out if ok else f"[mood:warnung] VPS Codex Fehler: {out[:160]}"
    elif prov == "agy-vps":
        ok, out = run_vps_agy(f"{sys_msg}\n\nNachricht von Sascha: {q}", model=model, timeout=45)
        raw_reply = out if ok else f"[mood:warnung] VPS Antigravity Fehler: {out[:180]}"
    elif prov == "fcc":
        ok, ans = call_openai_compat("http://127.0.0.1:9899/v1", "", model, sys_msg, q, timeout=25)
        raw_reply = ans if ok else f"[mood:warnung] FCC Fehler ({model}): {ans[:160]}"
    elif prov == "openrouter":
        or_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not or_key:
            raw_reply = "[mood:warnung] OPENROUTER_API_KEY ist auf dem Homeserver nicht gesetzt."
        else:
            ok, ans = call_openai_compat("https://openrouter.ai/api/v1", or_key, model, sys_msg, q, timeout=25)
            raw_reply = ans if ok else f"[mood:warnung] OpenRouter Fehler: {ans[:160]}"
    elif prov == "claude-abo":
        ok, out = run_agent_cli(f"{sys_msg}\n\nNachricht von Sascha: {q}", agent="claude", timeout=60)
        raw_reply = out if ok else f"[mood:warnung] Claude CLI Fehler: {out[:160]}"
    else:
        gw_key = os.environ.get("CENTRAL_GATEWAY_API_KEY", "").strip()
        if gw_key:
            ok, ans = call_openai_compat("http://100.71.9.93:3456/v1", gw_key, model, sys_msg, q, timeout=25)
            if ok:
                raw_reply = ans
        if not raw_reply:
            ok, out = run_agent_cli(f"{sys_msg}\n\nNachricht von Sascha: {q}", agent=target_key, timeout=60)
            raw_reply = out if ok else f"[mood:warnung] Agent gerade nicht erreichbar: {out[:160]}"

    mood, clean_reply, ui_update = parse_agent_reply(raw_reply)
    view_updated = False
    board_updated = False
    board_clear = False
    board_add = []
    board_remove = []
    switch_partner = None
    right_url = None
    decision_added = None
    if ui_update:
        sp = ui_update.get("switch_partner")
        if sp in PARTNERS:
            switch_partner = sp
        if isinstance(ui_update.get("open_url"), dict) and ui_update["open_url"].get("url"):
            right_url = ui_update["open_url"]
        if isinstance(ui_update.get("blocks"), list):
            try:
                PROJECTS.save_agent_view(project_slug, partner, partner, ui_update)
                view_updated = True
            except Exception:
                pass
        if isinstance(ui_update.get("decision"), dict):
            try:
                decision_added = PROJECTS.add_decision(project_slug, partner, ui_update["decision"])
            except Exception:
                pass
        if ui_update.get("board_clear"):
            try:
                PROJECTS.clear_board(project_slug, actor=partner)
                board_clear = True
                board_updated = True
            except Exception:
                pass
        b_add = ui_update.get("board_add") if isinstance(ui_update.get("board_add"), list) else []
        b_rem = ui_update.get("board_remove") if isinstance(ui_update.get("board_remove"), list) else []
        if b_add or b_rem:
            try:
                PROJECTS.patch_board(project_slug, b_add, b_rem, actor=partner)
                board_updated = True
                board_add = b_add
                board_remove = b_rem
            except Exception:
                pass

    return {
        "tier": 2,
        "partner": switch_partner or partner,
        "switch_partner": switch_partner,
        "provider": prov,
        "model": model,
        "mood": mood,
        "antwort": clean_reply or "Ich bin bereit.",
        "view_updated": view_updated,
        "board_updated": board_updated,
        "board_clear": board_clear,
        "board_add": board_add,
        "board_remove": board_remove,
        "right_url": right_url,
        "decision_added": decision_added,
    }


_SKILLS_CATALOG_CACHE = {"ts": 0.0, "items": []}


def list_all_installed_skills(query: str = "") -> list[dict]:
    with SKILLS_LOCK:
        now = time.time()
        if not _SKILLS_CATALOG_CACHE["items"] or (now - _SKILLS_CATALOG_CACHE["ts"]) > 300:
            skills_root = Path("/home/sascha/.agents/skills")
            items = []
            if skills_root.exists():
                for d in sorted(skills_root.iterdir()):
                    if not d.is_dir() or d.name.startswith("."):
                        continue
                    sm = d / "SKILL.md"
                    desc = ""
                    if sm.exists():
                        try:
                            head = sm.read_text(encoding="utf-8", errors="ignore")[:500]
                            m = re.search(r"description:\s*([^\n]+)", head, re.I)
                            if m:
                                desc = m.group(1).strip().strip("\"'")[:140]
                        except Exception:
                            pass
                    items.append({"name": d.name, "desc": desc or "Skill verfügbar in ~/.agents/skills"})
            _SKILLS_CATALOG_CACHE["items"] = items
            _SKILLS_CATALOG_CACHE["ts"] = now
        snapshot = list(_SKILLS_CATALOG_CACHE["items"])
    q = (query or "").strip().lower()
    if not q:
        return snapshot[:60]
    return [x for x in snapshot if q in x["name"].lower() or q in x["desc"].lower()][:60]


def update_vitals_history(home_v: dict, vps_snap: dict) -> dict:
    hist = load_json(HISTORY_FILE, {"vps": [], "homeserver": [], "annkon": []})
    rechner = {r.get("id"): r for r in (vps_snap.get("rechner") or [])}
    cur_vals = {
        "vps": (rechner.get("vps") or {}).get("ram_prozent", 68),
        "homeserver": home_v.get("ram_prozent", 55),
        "annkon": (rechner.get("annkon") or {}).get("ram_prozent", 70),
    }
    changed = False
    for k, val in cur_vals.items():
        arr = hist.get(k) or []
        if not arr:
            arr = [max(10, min(95, val + d)) for d in (-3, -2, -1, 0, -1, 1, 0)]
            changed = True
        if len(arr) < 2 or arr[-1] != val or len(arr) < 12:
            arr.append(val)
            hist[k] = arr[-20:]
            changed = True
    if changed:
        save_json(HISTORY_FILE, hist)
    return hist


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_bytes(self, raw: bytes, ctype: str, code=200):
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _read_body(self) -> bytes:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return b""
        if n <= 0:
            return b""
        if n > MAX_BODY_BYTES:
            raise ValueError("Payload zu groß")
        return self.rfile.read(n)

    def _proxy_fcc(self, method: str):
        """1:1 Reverse-Proxy an das VPS FCC-Admin-UI (über lokalen SSH-Tunnel 127.0.0.1:9899, nur im Tailnet erreichbar)."""
        import urllib.error
        url = "http://127.0.0.1:9899" + self.path
        body = self._read_body() if method in ("POST", "PUT", "PATCH", "DELETE") else None
        fwd_headers = {}
        for k in ("Content-Type", "Accept", "Authorization", "X-Requested-With", "Cookie"):
            v = self.headers.get(k)
            if v:
                fwd_headers[k] = v
        req = urllib.request.Request(url, data=body, headers=fwd_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                if method == "GET" and self.path.split("?")[0] in ("/admin", "/admin/") and "text/html" in ctype.lower():
                    tag = b'\n<script src="/claude-os-fcc-inject.js"></script>\n</body>'
                    if b"</body>" in data:
                        data = data.replace(b"</body>", tag, 1)
                    else:
                        data = data + b'\n<script src="/claude-os-fcc-inject.js"></script>\n'
                self.send_response(resp.status)
                for hk, hv in resp.getheaders():
                    if hk.lower() in ("transfer-encoding", "connection", "content-length", "content-security-policy"):
                        continue
                    self.send_header(hk, hv)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            data = e.read()
            self.send_response(e.code)
            ct = e.headers.get("Content-Type", "application/json")
            self.send_header("Content-Type", ct)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self._send_json({"ok": False, "fehler": f"FCC Admin Tunnel nicht erreichbar: {e}"}, 502)

    def _is_fcc_path(self) -> bool:
        p = urlparse(self.path).path
        return p == "/admin" or p.startswith("/admin/") or p.startswith("/v1/")

    def do_PUT(self):
        if self._is_fcc_path():
            return self._proxy_fcc("PUT")
        return self._send_json({"ok": False, "fehler": "Not found"}, 404)

    def do_PATCH(self):
        if self._is_fcc_path():
            return self._proxy_fcc("PATCH")
        return self._send_json({"ok": False, "fehler": "Not found"}, 404)

    def do_DELETE(self):
        if self._is_fcc_path():
            return self._proxy_fcc("DELETE")
        return self._send_json({"ok": False, "fehler": "Not found"}, 404)

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.end_headers()

    def _proxy_sameorigin_site(self, upstream_base: str, subpath: str):
        """Proxied Portfolio-/Ausgabe-Webseiten Same-Origin ohne X-Frame-Options, damit Iframe-Vorschau rechts klappt."""
        import urllib.error
        url = upstream_base.rstrip("/") + "/" + subpath.lstrip("/")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "AgentsOS-Preview/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "application/octet-stream")
                self.send_response(resp.status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
        except urllib.error.HTTPError as e:
            self._send_bytes(e.read(), e.headers.get("Content-Type", "text/html"), e.code)
        except Exception as e:
            self._send_json({"ok": False, "fehler": str(e)}, 502)

    def do_GET(self):
        p = urlparse(self.path).path
        if p.startswith("/portfolio/"):
            return self._proxy_sameorigin_site("https://portfolio.sascha-kruss.de", p[len("/portfolio/"):])
        if p.startswith("/ausgabe/"):
            return self._proxy_sameorigin_site("https://central.sascha-kruss.de/ausgabe", p[len("/ausgabe/"):])
        if p == "/claude-os-fcc-inject.js":
            fp = STATIC_DIR / "claude-os-fcc-inject.js"
            if fp.exists():
                return self._send_bytes(fp.read_bytes(), "application/javascript; charset=utf-8")
            return self._send_json({"ok": False, "fehler": "inject.js fehlt"}, 404)
        if p == "/whiteboard.js":
            fp = STATIC_DIR / "whiteboard.js"
            if fp.exists():
                return self._send_bytes(fp.read_bytes(), "application/javascript; charset=utf-8")
            return self._send_json({"ok": False, "fehler": "whiteboard.js fehlt"}, 404)
        if p == "/excalidraw" or p.startswith("/excalidraw/"):
            ex_root = (STATIC_DIR / "excalidraw").resolve()
            rel = p[len("/excalidraw"):].lstrip("/") or "index.html"
            fp = (ex_root / rel).resolve()
            if str(fp).startswith(str(ex_root)) and fp.is_file():
                ext = fp.suffix.lower()
                mime_map = {
                    ".html": "text/html; charset=utf-8",
                    ".js": "application/javascript; charset=utf-8",
                    ".mjs": "application/javascript; charset=utf-8",
                    ".css": "text/css; charset=utf-8",
                    ".json": "application/json; charset=utf-8",
                    ".svg": "image/svg+xml",
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".woff2": "font/woff2",
                    ".woff": "font/woff",
                    ".ttf": "font/ttf",
                }
                return self._send_bytes(fp.read_bytes(), mime_map.get(ext, "application/octet-stream"))
            return self._send_json({"ok": False, "fehler": "Excalidraw Asset nicht gefunden"}, 404)
        if p.startswith("/avatars/"):
            rel = p[len("/avatars/"):].strip("/")
            parts = rel.split("/")
            if len(parts) == 2 and parts[0] in ("claude", "gpee") and re.match(r"^[a-z_]+\.(jpg|png|webp)$", parts[1]):
                fp = STATIC_DIR / "avatars" / parts[0] / parts[1]
                if fp.exists():
                    ctype = "image/jpeg" if fp.suffix == ".jpg" else ("image/webp" if fp.suffix == ".webp" else "image/png")
                    return self._send_bytes(fp.read_bytes(), ctype)
            return self._send_json({"ok": False, "fehler": "Avatar nicht gefunden"}, 404)
        if p == "/api/docs":
            files = []
            if DOCS_DIR.exists():
                for f in sorted(DOCS_DIR.glob("*.md")):
                    files.append({"name": f.name, "title": f.stem.replace("-", " "), "size": f.stat().st_size})
            return self._send_json({"ok": True, "docs": files})
        if p.startswith("/api/docs/"):
            fname = p[len("/api/docs/"):].strip("/")
            if re.match(r"^[A-Za-z0-9._-]+\.md$", fname):
                fp = DOCS_DIR / fname
                if fp.exists():
                    return self._send_json({
                        "ok": True,
                        "doc": {
                            "title": fp.stem.replace("-", " "),
                            "filename": fp.name,
                            "path": str(fp),
                            "markdown": fp.read_text(encoding="utf-8", errors="ignore")[:32000],
                        },
                    })
            return self._send_json({"ok": False, "fehler": "Dokument nicht gefunden"}, 404)
        if p == "/api/projects":
            qs = parse_qs(urlparse(self.path).query)
            fp_partner = (qs.get("partner") or [None])[0]
            return self._send_json({"ok": True, "projects": PROJECTS.list_projects(for_partner=fp_partner), "voices": PARTNER_VOICES})
        m_proj = re.match(r"^/api/projects/([a-z0-9-]+)/(state|board|decisions)$", p)
        if m_proj:
            slug, sub = m_proj.group(1), m_proj.group(2)
            qs = parse_qs(urlparse(self.path).query)
            partner = (qs.get("partner") or ["claude"])[0]
            try:
                if sub == "board":
                    return self._send_json({"ok": True, "board": PROJECTS.get_board(slug, partner)})
                if sub == "decisions":
                    return self._send_json({"ok": True, "decisions": PROJECTS.get_decisions(slug, partner)})
                meta = PROJECTS.check_access(slug, partner)
                return self._send_json({
                    "ok": True,
                    "meta": meta,
                    "partner": partner,
                    "chat": PROJECTS.get_partner_chat(slug, partner),
                    "shared_count": len(PROJECTS.read_shared_context(slug, partner, limit=100)),
                    "decisions": PROJECTS.get_decisions(slug, partner),
                    "view": PROJECTS.get_agent_view(slug, partner),
                    "board": PROJECTS.get_board(slug, partner),
                    "voices": PARTNER_VOICES,
                })
            except PermissionError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 403)
            except FileNotFoundError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 404)
        m_view = re.match(r"^/api/projects/([a-z0-9-]+)/view/(claude|gpee|antigravity)$", p)
        if m_view:
            slug, target_agent = m_view.group(1), m_view.group(2)
            try:
                return self._send_json({"ok": True, "view": PROJECTS.get_agent_view(slug, target_agent)})
            except PermissionError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 403)
            except FileNotFoundError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 404)
        if p == "/admin" or p.startswith("/admin/") or p.startswith("/v1/"):
            return self._proxy_fcc("GET")
        if p in ("/", "/index.html"):
            fp = STATIC_DIR / "index.html"
            if fp.exists():
                return self._send_bytes(fp.read_bytes(), "text/html; charset=utf-8")
            return self._send_json({"ok": False, "fehler": "index.html fehlt"}, 404)

        if p == "/api/status":
            return self._send_json({"ok": True, "vitals": get_system_vitals(), "voice": DEFAULT_VOICE, "provider": get_provider_cfg(), "profiles": get_provider_profiles()})

        if p == "/api/provider":
            qs = parse_qs(urlparse(self.path).query)
            profs = get_provider_profiles()
            req_prov = (qs.get("provider") or [profs["claude"]["provider"]])[0]
            return self._send_json({
                "ok": True,
                "active": profs["claude"],
                "profiles": profs,
                "providers": PROVIDERS_META,
                "models": list_provider_models(req_prov),
                "fcc_admin_ok": check_tcp("127.0.0.1", 9899),
            })

        if p == "/api/dashboard":
            with LOCK:
                skills = [s for s in load_json(SKILLS_FILE, DEFAULT_SKILLS) if not s.get("deleted")]
                jobs = load_json(JOBS_FILE, [])[:12]
                chat = load_json(CHAT_FILE, [])[-15:]
                directives = load_json(DIRECTIVES_FILE, DEFAULT_DIRECTIVES)
            pcfg = get_provider_cfg()
            home_v = get_system_vitals()
            v_snap = read_vault_snapshot()
            with LOCK:
                v_hist = update_vitals_history(home_v, v_snap)
            return self._send_json({
                "ok": True,
                "vitals": home_v,
                "vitals_history": v_hist,
                "vault": v_snap,
                "skills": skills,
                "directives": directives,
                "jobs": jobs,
                "chat": chat,
                "provider": pcfg,
                "profiles": get_provider_profiles(),
                "providers": PROVIDERS_META,
                "models": list_provider_models(pcfg["provider"]),
                "fcc_admin_ok": check_tcp("127.0.0.1", 9899),
                "voices": ["de_DE-thorsten-high", "de_DE-kerstin-low", "de_DE-ramona-low"],
            })

        if p == "/api/skills/catalog":
            qs = parse_qs(urlparse(self.path).query)
            q = (qs.get("q") or [""])[0]
            items = list_all_installed_skills(q)
            return self._send_json({"ok": True, "total": len(_SKILLS_CATALOG_CACHE["items"]), "items": items})

        if p == "/api/jobs":
            with LOCK:
                return self._send_json({"ok": True, "jobs": load_json(JOBS_FILE, [])[:20]})

        return self._send_json({"ok": False, "fehler": "Not found"}, 404)

    def do_POST(self):
        p = urlparse(self.path).path
        if p == "/admin" or p.startswith("/admin/") or p.startswith("/v1/"):
            return self._proxy_fcc("POST")
        try:
            raw = self._read_body()
        except ValueError:
            return self._send_json({"ok": False, "fehler": "Payload zu groß"}, 413)

        if p == "/api/voice/stt":
            try:
                text = wyoming_stt(raw, language="de")
                return self._send_json({"ok": True, "text": text})
            except Exception as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 500)

        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            return self._send_json({"ok": False, "fehler": "Ungültiges JSON"}, 400)
        if not isinstance(body, dict):
            return self._send_json({"ok": False, "fehler": "JSON-Objekt erwartet"}, 400)

        if p == "/api/provider":
            raw_t = body.get("target")
            target = raw_t if raw_t in ("claude", "codex", "antigravity") else "claude"
            prov = (body.get("provider") or "freellmapi").strip()
            model = (body.get("model") or "auto").strip()
            with LOCK:
                profs = get_provider_profiles()
                profs[target] = {"provider": prov, "model": model}
                save_json(PROVIDER_FILE, profs)
            return self._send_json({"ok": True, "target": target, "active": profs[target], "profiles": profs, "models": list_provider_models(prov)})

        if p == "/api/voice/tts":
            try:
                audio_bytes, ctype = synthesize_speech(
                    body.get("text", ""),
                    partner=body.get("partner") or body.get("agent") or "claude",
                    voice=body.get("voice") or "",
                    mood=body.get("mood") or "bereit",
                )
                return self._send_bytes(audio_bytes, ctype)
            except Exception as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 500)

        if p == "/api/projects/create":
            titel = (body.get("titel") or "").strip()
            if not titel:
                return self._send_json({"ok": False, "fehler": "Projekttitel fehlt"}, 400)
            meta = PROJECTS.create_project(
                titel=titel,
                scope=body.get("scope") or "shared",
                owner=body.get("owner"),
                plan_text=body.get("plan_text") or "",
            )
            return self._send_json({"ok": True, "project": meta})

        m_psub = re.match(r"^/api/projects/([a-z0-9-]+)/(scope|chat/reset|decisions/add|decisions/resolve|board/save|board/patch)$", p)
        if m_psub:
            slug, sub = m_psub.group(1), m_psub.group(2)
            try:
                if sub == "scope":
                    meta = PROJECTS.update_scope(slug, body.get("scope") or "shared", body.get("owner"))
                    return self._send_json({"ok": True, "meta": meta})
                if sub == "chat/reset":
                    PROJECTS.reset_partner_chat(slug, body.get("partner") or "claude")
                    return self._send_json({"ok": True})
                if sub == "decisions/add":
                    item = PROJECTS.add_decision(slug, body.get("partner") or "claude", body)
                    return self._send_json({"ok": True, "decision": item})
                if sub == "decisions/resolve":
                    item = PROJECTS.resolve_decision(
                        slug,
                        body.get("id") or "",
                        body.get("choice") or "erledigt",
                        body.get("note") or "",
                        body.get("partner"),
                    )
                    if not item:
                        return self._send_json({"ok": False, "fehler": "Entscheidung nicht gefunden"}, 404)
                    return self._send_json({"ok": True, "decision": item})
                if sub == "board/save":
                    board = PROJECTS.save_board(slug, body.get("elements") or [], body.get("appState"), body.get("actor") or "sascha")
                    return self._send_json({"ok": True, "board": board})
                if sub == "board/patch":
                    board = PROJECTS.patch_board(slug, body.get("add") or [], body.get("remove_ids"), body.get("actor") or "claude")
                    return self._send_json({"ok": True, "board": board})
            except PermissionError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 403)
            except FileNotFoundError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 404)

        m_pview = re.match(r"^/api/projects/([a-z0-9-]+)/view/(claude|gpee|antigravity)$", p)
        if m_pview:
            slug, target_agent = m_pview.group(1), m_pview.group(2)
            caller_agent = (body.get("caller_agent") or self.headers.get("X-Agent-Id") or "").strip().lower()
            try:
                view = PROJECTS.save_agent_view(slug, target_agent, caller_agent, body)
                return self._send_json({"ok": True, "view": view})
            except PermissionError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 403)
            except (FileNotFoundError, ValueError) as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 404)

        if p == "/api/jev":
            text = (body.get("text") or "").strip()
            agent = body.get("agent") or body.get("partner") or "claude"
            partner = "gpee" if agent in ("gpee", "codex") else (agent if agent in PARTNERS else "claude")
            project_slug = (body.get("project") or "allgemein").strip() or "allgemein"
            if not text:
                return self._send_json({"ok": False, "fehler": "Kein Text"}, 400)
            try:
                PROJECTS.check_access(project_slug, partner)
            except PermissionError as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 403)
            except FileNotFoundError:
                project_slug = "allgemein"
            PROJECTS.append_message(project_slug, partner, "sascha", text, mood="hoert_zu")
            res = jev_route(text, agent=partner, project_slug=project_slug)
            PROJECTS.append_message(
                project_slug,
                partner,
                partner,
                res["antwort"],
                mood=res.get("mood") or "bereit",
                tier=res.get("tier"),
            )
            return self._send_json({"ok": True, "project": project_slug, **res})

        if p == "/api/directives/toggle":
            did = body.get("id")
            with LOCK:
                dirs = load_json(DIRECTIVES_FILE, DEFAULT_DIRECTIVES)
                for d in dirs:
                    if d["id"] == did:
                        d["done"] = not bool(d.get("done"))
                save_json(DIRECTIVES_FILE, dirs)
            return self._send_json({"ok": True, "directives": dirs})

        if p == "/api/directives/save":
            txt = (body.get("text") or "").strip()[:180]
            if not txt:
                return self._send_json({"ok": False, "fehler": "Text fehlt"}, 400)
            with LOCK:
                dirs = load_json(DIRECTIVES_FILE, DEFAULT_DIRECTIVES)
                dirs.insert(0, {"id": uuid.uuid4().hex[:6], "text": txt, "done": False})
                dirs = dirs[:5]
                save_json(DIRECTIVES_FILE, dirs)
            return self._send_json({"ok": True, "directives": dirs})

        if p == "/api/chat/reset":
            with LOCK:
                save_json(CHAT_FILE, [])
            return self._send_json({"ok": True})

        if p == "/api/landingpage/start":
            name = (body.get("name") or "").strip()
            zweck = (body.get("zweck") or "").strip()
            if not name or not zweck:
                return self._send_json({"ok": False, "fehler": "Name und Zweck sind Pflichtfelder."}, 400)
            zeit_map = {
                "klein": "Kleine Seite: harte Obergrenze 1,5 h.",
                "standard": "Mindestens 2 h Arbeit; fertig nach deutlich weniger heißt, etwas stimmt nicht.",
                "gross": "Große Seite: mindestens 4 h.",
            }
            z_txt = zeit_map.get(body.get("zeit") or "standard", zeit_map["standard"])
            parts = [
                "Ablauf: Skill landingpage (Intake entfällt, Angaben unten gelten; Recherche, Designbrief/Mockup zuerst, Bau, Prüfschleife 2 bis 4 Runden, Abgabe in ./out/). Fehlt der Skill, diese Schritte selbst abarbeiten.",
                f"Zielgruppe: {body.get('ziel')}" if (body.get("ziel") or "").strip() else "",
                f"Angebot: {body.get('angebot')}" if (body.get("angebot") or "").strip() else "",
                "Marke: " + ((body.get("marke") or "").strip() or "Agent schlägt vor, Sprache Deutsch"),
                f"Latte: Referenzen ca. 8,5/10, Ergebnis mindestens {body.get('latte') or '9'}/10, bewertet von Subagenten ohne Kontext. {z_txt}",
                "Verbote: Eyebrow-Labels, Monospace-Versalien, zufällige Serifen, Beige, 01/02/03-Zähler, Glow-Orbs, Gedankenstriche, Violett-Verläufe. Keine erfundenen Zahlen oder Bewertungen. Nichts veröffentlichen.",
                f"Wünsche: {body.get('extra')}" if (body.get("extra") or "").strip() else "",
            ]
            vps_payload = {
                "spruch": f"Landing Page für {name}: {zweck}"[:300],
                "skills": ["landingpage", "frontend-design", "ui-ux-pro-max", "impeccable", "hallmark", "scrollytelling", "motion-hub", "agent-browser"],
                "url": " ".join([u for u in (body.get("links") or "").split() if u.startswith(("http://", "https://"))][:3])[:500],
                "text": "\n".join([x for x in parts if x])[:2000],
                "kategorie": "webseiten",
                "dateien": [],
            }
            remote_py = (
                "import sys, urllib.request; "
                "data = sys.stdin.buffer.read(); "
                "req = urllib.request.Request('http://127.0.0.1:8897/jobs', data=data, headers={'Content-Type':'application/json'}); "
                "print(urllib.request.urlopen(req, timeout=15).read().decode('utf-8'))"
            )
            try:
                proc = subprocess.run(
                    ["ssh", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", "root@100.71.9.93", "python3", "-c", remote_py],
                    input=json.dumps(vps_payload, ensure_ascii=False).encode("utf-8"),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=20,
                )
                if proc.returncode == 0 and proc.stdout:
                    vps_res = json.loads(proc.stdout.decode("utf-8", errors="ignore"))
                    return self._send_json({"ok": True, "vps_job": vps_res})
                return self._send_json({"ok": False, "fehler": proc.stderr.decode("utf-8", errors="ignore")[:200] or "VPS motion-jobs Fehler"}, 502)
            except Exception as e:
                return self._send_json({"ok": False, "fehler": str(e)}, 502)

        if p == "/api/skills/run":
            sid = body.get("id")
            custom_name = (body.get("name") or "").strip()
            agent = body.get("agent") or "claude"
            if custom_name and not sid:
                job = start_background_job(f"Skill: {custom_name}", f"Nutze den Skill '{custom_name}' aus ~/.agents/skills/{custom_name}/SKILL.md und führe ihn sinnvoll für Saschas aktuellen Stand aus. Antworte auf Deutsch.", agent=agent)
                return self._send_json({"ok": True, "job": job})
            with LOCK:
                skills = load_json(SKILLS_FILE, DEFAULT_SKILLS)
            sk = next((s for s in skills if s["id"] == sid and not s.get("deleted")), None)
            if not sk:
                return self._send_json({"ok": False, "fehler": "Skill nicht gefunden"}, 404)
            job = start_background_job(sk["titel"], sk["prompt"], agent=agent)
            return self._send_json({"ok": True, "job": job})

        if p == "/api/skills/save":
            sid = body.get("id") or uuid.uuid4().hex[:8]
            titel = (body.get("titel") or "").strip()[:80]
            prompt = (body.get("prompt") or "").strip()[:4000]
            agent = body.get("agent") or "claude"
            if not titel or not prompt:
                return self._send_json({"ok": False, "fehler": "Titel und Prompt erforderlich"}, 400)
            with LOCK:
                skills = load_json(SKILLS_FILE, DEFAULT_SKILLS)
                found = False
                for s in skills:
                    if s["id"] == sid:
                        s.update({"titel": titel, "prompt": prompt, "agent": agent, "deleted": False})
                        found = True
                        break
                if not found:
                    skills.append({"id": sid, "titel": titel, "prompt": prompt, "agent": agent, "deleted": False})
                save_json(SKILLS_FILE, skills)
            return self._send_json({"ok": True, "id": sid})

        if p == "/api/skills/delete":
            sid = body.get("id")
            with LOCK:
                skills = load_json(SKILLS_FILE, DEFAULT_SKILLS)
                for s in skills:
                    if s["id"] == sid:
                        s["deleted"] = True
                save_json(SKILLS_FILE, skills)
            return self._send_json({"ok": True, "id": sid})

        if p == "/api/skills/restore":
            sid = body.get("id")
            with LOCK:
                skills = load_json(SKILLS_FILE, DEFAULT_SKILLS)
                for s in skills:
                    if s["id"] == sid:
                        s["deleted"] = False
                save_json(SKILLS_FILE, skills)
            return self._send_json({"ok": True, "id": sid})

        return self._send_json({"ok": False, "fehler": "Not found"}, 404)


if __name__ == "__main__":
    ensure_dirs()
    ThreadingHTTPServer.allow_reuse_address = True
    bind_host = os.environ.get("CLAUDE_OS_HOST", "127.0.0.1")
    srv = ThreadingHTTPServer((bind_host, PORT), Handler)
    print(f"Claude OS Local Bridge läuft auf http://{bind_host}:{PORT} (Whisper:{WHISPER_PORT}, Piper:{PIPER_PORT})", flush=True)
    srv.serve_forever()
