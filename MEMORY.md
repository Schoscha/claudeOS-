# MEMORY.md — AgentsOS (Schnelleinstieg für alle Agenten & Sessions)

**Zuletzt aktualisiert:** 2026-12-05 (13:30)
**Projektname:** **AgentsOS** (umbenannt von Claude OS am 2026-12-05)
**GitHub-Repo:** `https://github.com/Schoscha/claudeOS-` (Branch `main`, Push über VPS-SSH-Auth `git@github.com:Schoscha/claudeOS-.git`)
**Lokaler Workspace (Lenovo):** `c:\Users\Neu\Documents\claudeOS`
**Aktiver Plan (v3):** `docs/PLAN-agentsos-v3-echte-agenten.md` (Kopie auf VPS `/srv/central-bauen/offene Arbeitsauftraege/2026-12-05-PLAN-agentsos-v3-echte-agenten.md`)
**Tagebuch auf VPS:** `/test-sascha/KI-Tools/2026-12-05_0532_claude-os-v2-editorial-gold-3-partner.md`

---

## 1. Verbindliche Regeln & Design-Quelle (NIEMALS brechen!)
- **Einzige Design-Quelle:** **Editorial Gold** (identisch zu Obsidian `editorial-gold-dashboard` und VPS `central.sascha-kruss.de/claude-os/index.html`, lokale Kopie: `docs/vps-editorial-gold-source.html`):
  - Anthrazit `#0e1217` / `#12161c` / `#141920` / `#1a2028`
  - Editorial Gold `#d4af37` / `#e6c978` / `#b5892d`
  - Champagner-Creme Karten (`#f3ead8` → `#efe2c8`, dunkle Schrift `#181c22`)
  - Schriften: `EB Garamond`, `Inter`, `JetBrains Mono`
  - **KEIN Neon-Mint / Grün!**
- **Durchgehende Leucht-Leiste ganz oben (`#topGlowBar`, 4 px, immer sichtbar auf jeder Ansicht/Modal):**
  - **Claude:** beige-orange (`#f3ead8` → `#e07a5f`)
  - **Gpee:** Neon-Regenbogen (`#00f5d4`, `#ff2a85`, `#ffe600`, `#9b5de5`, `#00bbf9`)
  - **Antigravity:** bunt (sanfter Live-Ring-Verlauf)
- **Layout:** Topbar blendet beim Scrollen aus → 2 Vollbild-Kacheln (`100dvh`), darunter nichts; Handy (`<= 980px`) mit `100vw` Horizontal-Snap-Swipe (`scroll-snap-type: x mandatory; scroll-snap-stop: always`) + fester 40-px-Bottom-Leiste (`● Agent` / `◎ Bühne`). Gesicht/Figur links **niemals** von Menüs verdeckt!
- **Plan-und-Prüf-Pflicht (Sascha, 2026-12-05):** Bei > 2 Schritten pro Turn IMMER erst Plan in ein Dokument schreiben, Freigabe abwarten, vorher Backup ziehen, umsetzen und **jeden einzelnen Planpunkt gegen die echte laufende Instanz prüfen**, bevor „fertig“ gemeldet wird.
- **Verbund-Schutz:**
  - **Central Station** auf VPS (`sascha-kruss-1`) **niemals** verändern.
  - **Annkon GPU (`100.87.246.36`)**: **nichts dauerhaft speichern** (§24), GPU für LLM/ComfyUI frei halten.
  - **Pläne (§23):** Jeden Plan zusätzlich nach `sascha-kruss-1:/srv/central-bauen/offene Arbeitsauftraege/` kopieren.
  - **Keine Secrets lesen oder ausgeben** (§5–§7).

---

## 2. Server, Dienste, Zugriffe & Pfade
| Komponente | Server / Pfad | URL / Port / Zugriff |
|---|---|---|
| **AgentsOS (Haupt-URL, PC & Handy)** | VPS Nginx `sascha-kruss-1:/etc/nginx/sites-enabled/chat.sascha-kruss.de.conf` (Tailnet frei, extern Central-Login, Let's Encrypt bis 2027-03-05) | `https://chat.sascha-kruss.de/` |
| **AgentsOS Backend (Python)** | Homeserver `sascha@100.114.8.45:/home/sascha/Projects/claude-os/src/server.py` + `projects_store.py` (Systemd `claude-os-homeserver.service`) | `https://homeserver-omarchy.tailec36ce.ts.net:8899/` (`127.0.0.1:8899`) |
| **Self-hosted Excalidraw** | Homeserver `/home/sascha/Projects/claude-os/excalidraw-app` → Build `src/static/excalidraw/` (`@excalidraw/excalidraw` v0.18.0) | `/excalidraw/` (Same-Origin!) |
| **Live Ring (Gemini Live)** | VPS `/opt/projekte/editorial-gold-live/` (`editorial-gold-live.service`, `127.0.0.1:8894`), Tunnel `claude-os-ring-tunnel.service` | `/live-ring/ring.html` (Achtung: `/api/health` aktuell `hasKey: false`!) |
| **Terminal (`tmux`)** | VPS `ttyd-station` (`127.0.0.1:7681`), Tunnel `claude-os-terminal-tunnel.service` | `/terminal/t/` |
| **FCC Admin** | VPS `fcc-server` (`127.0.0.1:9899`), Tunnel `claude-os-fcc-tunnel.service` | `/admin` |
| **FreeLLMAPI Gateway** | VPS `http://100.71.9.93:3456/v1/chat/completions` (Key in Homeserver `~/.bashrc` als `CENTRAL_GATEWAY_API_KEY`) | Natives OpenAI `tool_calls` in ~1–2 s live verifiziert! |
| **Avatare (12 Stimmungsbilder)** | Homeserver `src/static/avatars/{claude,gpee}/{bereit,hoert_zu,denkt,arbeitet,freut_sich,warnung}.jpg` | `/avatars/<partner>/<mood>.jpg` |
| **Projekt-Daten (OS-Wissen + Privat)** | Homeserver `/home/sascha/Projects/claude-os/data/projekte/<slug>/` (`PROJEKT.md`, `kontext.jsonl`, `chats/*.json`, `views/*.json`, `entscheidungen.json`, `board.excalidraw.json`) | `/api/projects/*` (`403` bei Cross-Agent-View-Write & Private-Zugriff) |
| **Backups** | Homeserver `/home/sascha/backups/` (`claude-os-2026-12-05-v2-pre.tar.gz`, `agentsos-2026-12-05-pre-12pt.tar.gz`, `agentsos-2026-12-05-pre-v25.tar.gz`) | lokal auf Homeserver |
| **Großer Laptop (`laptopgross`)** | `100.69.54.19`, Windows-User `Kruss` — **Zugriff über Sprung VPS/Homeserver:** `ssh sascha-kruss-1 "ssh laptopgross ..."` (PowerShell-Befehle per `-EncodedCommand` UTF-16LE Base64 senden!) | Referenz-Stack: `C:\Users\Kruss\Neuer Ordner\my-agent` (`fullstack-agent`) |

---

## 3. Echte Agenten-CLIs & Referenz-Stacks (Stand 2026-12-05)
- **Homeserver (`sascha@100.114.8.45`, in `~/.local/bin`):**
  - `claude` (`2.1.299`, `~/.claude/.credentials.json` vorhanden; Achtung: Default-Model `auto` in Settings → explizites `--model` prüfen)
  - `gemini` (`0.64.0`, ohne OAuth-Datei), `codex` (`0.162.1`, ohne Auth-Datei), `opencode`, `hermes` (`0.23.6`, konfiguriert), `openclaw`, `uv`, `ffmpeg`, Python `edge_tts`.
- **VPS (`sascha-kruss-1`):**
  - `/root/.local/bin/claude` (`2.1.337`, Login vorhanden — läuft laut CLI zwischen 2026-12-11 und 2026-12-14 ab!)
  - `/root/.local/bin/codex` (`0.172.0`, `/root/.codex/auth.json` vorhanden)
  - `/usr/bin/opencode` (`v2.4.2`, `opencode.service` aktiv)
  - `/root/.local/bin/hermes`, `/usr/bin/gemini` (`0.70.0`)
  - `/opt/projekte/agent-web/server/tools.py` (fertiges Tool-Framework: `read_file`, `write_file`, `edit_file`, `list_dir`, `search`, `run_command`)
- **Referenz-Stack `fullstack-agent` auf `laptopgross` (`C:\Users\Kruss\Neuer Ordner\my-agent`, Jared Rhodenizer, AGPL-3.0):**
  - `backtalk/backtalk/brain.py`: Warme, dauerhafte `ClaudeSDKClient`-Session mit Satz-Streaming (`include_partial_messages=True`, Flush bei `content_block_stop` vor Tool-Calls) und `reset_turn()`-Pipe-Drain nach Barge-In.
  - `backtalk/backtalk/ears.py` & `mouth.py`: Push-to-Talk vs. Open-Mic mit Speaker-Gate & Pre-Roll, Satz-TTS-Queue mit sofortigem Barge-In (`shut_up()`), ElevenLabs + Kokoro-Fallback.
  - `backtalk/backtalk/signals.py` + `ai-visualizer/core.js`: Signal-Bus (`idle | listening | thinking | speaking` + 64-Sample-Waveform).
  - `barehands/bin/board.sh` + `server.py`: HTTP-Kommandokanal (`POST /cmd` mit Allowlist), über den echte CLI-Agenten live die visuelle Bühne steuern.

---

## 4. Stimmen, Personas & Provider (Stand v2.5)
- **Gpee:** `C:\Users\Neu\Documents\gpee\PERSONA.md` (warm, direkt, verspielt, ärgert Sascha gern — „Kein passiver Chatbot“) · Neural-Stimme `de-DE-SeraphinaMultilingualNeural` (wählbar in `⚙ System`: Seraphina, Amala, Katja, Tanja) · Provider `freellmapi/auto` (~2,7 s; `codex-vps` im FCC Admin wählbar).
- **Claude:** kindlich-verspielt (`de-AT-JonasNeural`, `+24 Hz`, `+6 %`) · Provider `freellmapi/auto`.
- **Antigravity:** Gemini-ähnlich (`de-DE-FlorianMultilingualNeural` + Live-Ring) · Provider `freellmapi/gemini-3.8-flash`.
- **STT:** Browser `SpeechRecognition` (`de-DE`) primär + `wyoming-whisper` (`127.0.0.1:10300`, seekbare Temp-Datei) Fallback.

---

## 5. Bekannte Fallstricke (nie wieder reinlaufen!)
1. **Tailscale Serve → Remote-IP (`100.71.9.93:8894`) gibt HTTP `000`:** Immer lokalen SSH-Tunnel auf `127.0.0.1:<port>` nutzen (`claude-os-{ring,terminal,fcc}-tunnel.service`).
2. **Mobile CSS-Spezifität:** `@media (max-width: 980px)` muss immer am **Ende** von `<style>` stehen, sonst überschreiben spätere Desktop-Regeln `.left-dock` / `.topbar`.
3. **Excalidraw-Race beim Zeichnen:** Nach `EXCALIDRAW_PATCH` immer `loadProjectState(true)` (mit `skipBoard = true`) aufrufen, sonst überschreibt alter Board-State die frisch gezeichneten Elemente.
4. **Portfolio-Seiten im Iframe:** `portfolio.sascha-kruss.de` sendet `X-Frame-Options: SAMEORIGIN` → immer über den Homeserver-Same-Origin-Proxy `/portfolio/<slug>/` und `/ausgabe/<pfad>` laden!
5. **Stille Mikrofon-Fehler:** Niemals `srRec.onerror = () => {}` stumm schlucken! In v3 immer sichtbar in der Live-Status-Blase ausgeben + automatischer MediaRecorder/Whisper-Fallback.
6. **SSH auf Windows (`laptopgross`) von lokalem PowerShell über Linux-Jump:** Nie verschachtelte Anführungszeichen nutzen — PowerShell-Skripte per UTF-16LE Base64 (`powershell -NoProfile -EncodedCommand <b64>`) und Linux-Skripte per `stdin` (`bash -s` / `python3 -`, ohne `\r\n`) senden.

---

## 6. Aktueller Stand & nächster Schritt
- **v2.5 live & geprüft (`6dadb6c`):** Editorial Gold 2-Kachel-Layout (Desktop `100dvh` + Handy `100vw` Swipe), 12 Stimmungs-Avatare, Same-Origin Excalidraw, Partner-Wechsel (`JP/GP/Gpee/Claude/Antigravity`), Portfolio-Vorschau ohne `X-Frame-Options`, `💬`-Chat-Verlauf, Wakeword.
- **Nächster Schritt (wartet auf Saschas Freigabe):** Umsetzung **AgentsOS v3** gemäß `docs/PLAN-agentsos-v3-echte-agenten.md` (V1 Status-Blase, V2 Bühnen-Bus `/api/stage/cmd` + SSE, V3 echte 2-Stufen-Tool-&-CLI-Agenten, V4 Excalidraw `freedraw`/Herz, V5 PTT/Speaker-Gate/Satz-TTS-Barge-In, V6 Backup + 8-Punkte-Live-Abnahme).
