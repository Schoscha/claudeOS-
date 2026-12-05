# Implementierungsplan: AgentsOS v3 — Echte Tool- & CLI-Agenten, Live-Status-Blase & Vollständige Live-Sprache

**Datum:** 2026-12-05 (aktualisiert nach Analyse von `fullstack-agent` auf `laptopgross` und `editorial-gold-live` auf VPS)
**Status:** Bereit zur Freigabe durch Sascha (noch kein Produktionscode geändert)
**Projektname:** **AgentsOS** (verbindlich seit 2026-12-05)
**Live-URLs:**
- `https://chat.sascha-kruss.de/` (VPS Nginx → Homeserver, Tailnet frei, extern Central-Anmeldung)
- `https://homeserver-omarchy.tailec36ce.ts.net:8899/` (Homeserver direkt)
**Repo:** `https://github.com/Schoscha/claudeOS-` (lokal: `c:\Users\Neu\Documents\claudeOS`)

---

## 1. Ehrliche Diagnose (Warum v2.5 geklemmt hat)

1. **Keine echten Agenten im Chat:** In v2.5 sprach `server.py` einen zustandslosen Chat-Endpunkt (`/v1/chat/completions` ohne `tools`) an, ergänzt um fest verdrahtete Einzelregeln (Kreis, Rechteck, Fliesen Pink). Ein freies *„Mal mir ein rotes Herz“* oder selbstständiges Handeln konnten die drei Partner deshalb gar nicht eigenständig ausführen.
2. **Stumm verschluckte Mikrofon-Fehler & fehlende Rückmeldung:** Im Frontend standen `srRec.onerror = () => {}` und `wakeRec.onerror = () => {}`. Zwischen `12:47` und `12:55` kam im Backend **kein einziger** Sprach-Eintrag an — und im UI sah Sascha weder, ob das Mikrofon überhaupt aufnahm, noch was erkannt wurde oder welcher Fehler auftrat.
3. **Live-Ring (`editorial-gold-live`, VPS `:8894`) ohne API-Key:** Geprüft per `GET http://127.0.0.1:8894/api/health` → `{"status":"ok","hasKey":false}`. Der Ring rendert zwar optisch, kann aber seinen Gemini-Live-WebSocket (`/api/live-ws`) derzeit nicht verbinden, solange `GEMINI_API_KEY` im Dienst nicht gesetzt ist.

---

## 2. Analyse: Was wir von `fullstack-agent` (`laptopgross`) & `editorial-gold-live` übernehmen

### Fund auf `laptopgross` (`100.69.54.19`): `C:\Users\Kruss\Neuer Ordner\my-agent`
Dort läuft Jared Rhodenizers Open-Source-Stack **`fullstack-agent`** (`AGPL-3.0`) aus vier modularen Teilen:
- **`backtalk` (`brain.py`, `ears.py`, `mouth.py`, `signals.py`, `main.py`):**
  - **`WarmBrain` (`claude-agent-sdk` / `ClaudeSDKClient`):** Eine einzige **dauerhaft laufende, warme Claude-Code-Session** im Agenten-Ordner (kein Prozess-Neustart pro Nachricht, kein Kontext-Neuladen). Streamt komplette Sätze live (`include_partial_messages=True`, `_SENTENCE_END`) und flusht sofort vor Tool-Aufrufen (`content_block_stop`), damit *„Bin dran, ich zeichne dir das…“* sofort gesprochen wird statt Funkstille während eines Tools.
  - **`Ears` (`faster-whisper` + `webrtcvad`):** Push-to-Talk als sicherer Standard (Null-Echo) + Open-Mic mit **Speaker-Gate** (Mikro ignoriert die eigene Stimme beim Sprechen) und **Pre-Roll-Ringpuffer** (erste Silbe wird nie abgeschnitten).
  - **`Mouth` (Satz-Streaming + Barge-In):** Synthetisiert Satz für Satz in eine Warteschlange → erste Sätze starten nach ~1 s, `shut_up()` bricht laufende Ausgabe in ~150 ms sofort ab. Auf `laptopgross` ist **ElevenLabs (`eleven_multilingual_v2`)** konfiguriert, mit lokalem Fallback (`kokoro`).
  - **`signals.py` + `ai-visualizer` (`core.js`):** Ultraleichter Signal-Bus (`idle | listening | thinking | speaking` + 64-Sample-Waveform), den das Gesicht live abfragt.
- **`barehands` (`bin/board.sh` + `server.py`) — das stärkste Muster für unsere Bühne:**
  - Der echte Agent steuert die visuelle Oberfläche über einen **einfachen lokalen HTTP-Kommandokanal (`POST /cmd` mit erlaubten JSON-Aktionen)** — völlig egal, ob der Befehl von Claude Code, Codex, Gemini oder einer Tool-Loop kommt!

### Warum wir `backtalk` nicht 1:1 kopieren, sondern die 5 besten Muster in AgentsOS v3 übernehmen
- `backtalk` ist ein lokaler Desktop-Daemon für **einen** Agenten (nur Claude Code, lokales Windows-Mikrofon über `sounddevice`, Tastatur-PTT über `pynput`) — es funktioniert **nicht im Browser, nicht am Handy, nicht für 3 parallele Partner (Claude · Gpee · Antigravity)** und kennt weder Editorial Gold noch Excalidraw noch gemeinsames OS-Wissen.
- **Ergebnis:** Wir bauen **AgentsOS v3** als Web- & Handy-taugliche Umsetzung genau dieser 5 bewährten Architekturmuster — gekoppelt an deine **echten Agenten** auf Homeserver & VPS!

### Geprüfter Bestand echter Agenten auf Homeserver & VPS (Stand 2026-12-05)
- **Homeserver (`100.114.8.45`):** `claude` (`2.1.299`, Login vorhanden), `gemini` (`0.64.0`, ohne OAuth), `codex` (`0.162.1`, ohne Auth), `opencode`, `hermes` (`0.23.6`, konfiguriert), `edge_tts` (installiert), `ffmpeg` (installiert).
- **VPS (`100.71.9.93`):** `claude` (`2.1.337`, Login vorhanden — **Hinweis:** läuft laut CLI zwischen 2026-12-11 und 2026-12-14 ab!), `codex` (`0.172.0`, Auth vorhanden), `opencode` (`2.4.2`, Dienst läuft), `hermes`, `agent-web/server/tools.py`, **FreeLLMAPI** (`:3456`, natives OpenAI `tool_calls` in **1–2 s** live verifiziert!).

---

## 3. Architektur-Entwurf AgentsOS v3 (6 klare Arbeitspakete)

### V1 — Live-Status- & Transkript-Blase (Muster `ai-visualizer` + Null stumme Fehler)
- Ruhige Editorial-Gold-Status-Blase direkt oberhalb der Eingabeleiste der linken Kachel (**niemals** über Avatar-Gesicht/Figur):
  - **Mikrofon-Zustand + Pegel:** `🎙 Höre zu…` + Live-Zwischentext (`interimResults: true`) in Echtzeit während des Sprechens
  - **Erkannter Text:** `📝 Erkannt: „…“` (bleibt kurz sichtbar, damit Sascha sofort sieht, ob die Sprache richtig ankam)
  - **Denken & Werkzeug-Schritte (SSE live vom Server):** `🧠 Gpee denkt…` → `🛠 Werkzeug: draw_excalidraw` → `🛠 Werkzeug: open_right_stage`
  - **Sprechen:** `🔊 Gpee spricht…` (mit sofortigem Barge-In-Stopp bei neuem Sprechen oder Klick)
  - **Echte Fehler sichtbar + Auto-Fallback:** Kein `onerror = () => {}` mehr! Bei `not-allowed`, `network`, `service-not-allowed` oder `no-speech` erscheint ein klarer Hinweis in der Blase; bei Browser-STT-Ausfall (z. B. bestimmte Handy-Browser) automatischer Wechsel auf **MediaRecorder + Server-Whisper (`/api/stt`)**.

### V2 — Einheitlicher Bühnen-Kommandokanal (`barehands`-Muster: `POST /api/stage/cmd` + SSE `/api/stage/events`)
- Genau wie `barehands/bin/board.sh` bekommt der Homeserver einen abgesicherten, projektspezifischen Bühnen-Bus:
  - **`POST /api/stage/cmd`** (Allowlist: `draw_excalidraw`, `clear_excalidraw`, `switch_partner`, `open_url`, `open_doc`, `open_image`, `add_decision`, `set_status`)
  - **`GET /api/stage/events`** (Server-Sent Events an alle offenen Browser-Tabs auf PC & Handy → Live-Updates in < 100 ms ohne Seiten-Reload!)
  - **Kleines CLI-Werkzeug `/home/sascha/Projects/claude-os/bin/agentsos-stage`:** Damit können auch **echte Hintergrund-Agenten** (`claude`, `codex`, `opencode`, `hermes`) jederzeit direkt auf die Excalidraw-Leinwand zeichnen, Partner wechseln oder Ergebnisse rechts einblenden!

### V3 — Echte 2-Stufen-Agenten mit nativen Tools & Satz-Streaming (`backtalk`-Muster)
Alle drei Partner (**Claude**, **Gpee**, **Antigravity**) nutzen eine echte Agenten-Pipeline statt Einzel-Regexes:
1. **Schnellspur (1–2 s, Live-Dialog + Werkzeuge via FreeLLMAPI `tool_calls` + SSE-Streaming):**
   - Echte Personas (Gpee direkt aus `C:\Users\Neu\Documents\gpee\PERSONA.md`, Claude verspielt-direkt, Antigravity analytisch-klar).
   - Multi-Step Tool-Loop (bis zu 5 Schritte pro Turn) mit echten Werkzeugen:
     - `draw_excalidraw(elements, mode="append"|"replace")` — freie Formen, **Herzen/Skizzen (`freedraw`/`line`)**, Boxen, Pfeile, Texte, Flowcharts
     - `clear_excalidraw()` — leert die Leinwand komplett
     - `switch_partner(partner)` — schaltet komplette Oberfläche (**Avatar/Live-Ring, Leucht-Leiste, Stimme, Chat**) auf `claude | gpee | antigravity` um
     - `search_sites(query)` & `open_right_stage(kind, target, title)` — sucht & öffnet Portfolio-/Ausgabe-Webseiten (Same-Origin ohne `X-Frame-Options`), Dokumente oder Bilder rechts
     - `search_second_brain(query)` & `read_note(path)` — liest echte Notizen & Pläne aus Second-Brain / Projektordner
     - `add_decision_card(titel, fakten, vorschlag, optionen)` — legt Karten unter `Offen` an
     - `run_real_agent(partner, task)` — übergibt echte Coding-/System-/Recherche-Aufgaben direkt an den jeweiligen echten CLI-Agenten!
   - **Pre-Tool-Flush (von `backtalk/brain.py`):** Wenn ein Partner ein Werkzeug startet, sendet er sofort einen kurzen Zwischenstatus + Satz (*„Ich mal dir ein rotes Herz auf die Leinwand…“*), sodass Sascha nie vor totem Schweigen sitzt.
2. **Echte CLI-Anbindung für echte Aufgaben (Background-Worker mit Live-Status in der Blase + Ergebnis auf der Bühne):**
   - **Claude** → echter `claude`-CLI-Worker (Homeserver/VPS) mit Zugriff auf `agentsos-stage`
   - **Gpee** → echter `codex`-CLI-Worker (VPS, bereits eingeloggt) mit `gpee/PERSONA.md` & `agentsos-stage`
   - **Antigravity** → echter `opencode` / Tool-Worker (VPS) mit `agentsos-stage`
   - Alle Ergebnisse landen im gemeinsamen **OS-Wissen (`kontext.jsonl`)**, während **private Themen (`scope: "private"`)** und **Agenten-Views (`views/<agent>.json`, Cross-Write `403`)** zu 100 % isoliert bleiben.

### V4 — Excalidraw um echte freie Pfade (`freedraw` / `line`) + Live-Speichern erweitern
- Erweiterung von `/home/sascha/Projects/claude-os/excalidraw-app/src/main.jsx` (`normalizeSkeleton`) um `freedraw` und `line` mit `points`, `strokeColor`, `backgroundColor`, `fillStyle`, `strokeWidth`.
- Neubau nach `src/static/excalidraw/`.
- Alles, was Agenten zeichnen, landet als echtes editierbares & speicherbares Excalidraw-Element in `board.excalidraw.json` (und per `⚡ An <Agent>` kann Sascha eigene Änderungen sofort zurücksenden).

### V5 — Saubere Live-Sprache (Push-to-Talk + Hands-Free + Speaker-Gate + Satz-TTS + Barge-In)
- **Zwei klare Mikrofon-Modi** (wie in `backtalk/config.py`):
  - **Tippen/Halten (PTT, Standard für maximale Zuverlässigkeit):** Kein Echo, kein Selbst-Auslösen.
  - **Dauerhören (Hands-Free + Wakeword `{Agent} zuhören`):** Mit echtem **Speaker-Gate** (Mikro wird während der eigenen Sprachausgabe stummgeschaltet/ignoriert, kein Feedback-Loop).
- **Satz-für-Satz-TTS-Queue mit sofortigem Barge-In:** Erster Satz startet sofort, während Satz 2 noch erzeugt wird; sobald Sascha spricht oder tippt, stoppt laufende TTS sofort und die Warteschlange wird geleert.
- **Optional (auf Saschas Wunsch):**
  - Falls Sascha **ElevenLabs** (wie in `backtalk` auf `laptopgross`) auch in AgentsOS will → optionaler Schalter neben der kostenlosen Neural-Edge-TTS (`Seraphina`, `Amala`, `Katja`, `Tanja`, `Jonas`, `Florian`).
  - Falls Sascha **`GEMINI_API_KEY`** für `editorial-gold-live.service` (VPS `:8894`) hinterlegt → Antigravitys Live-Ring spricht sofort zusätzlich nativ per Gemini Live WebSocket!

### V6 — Backup, Regeln & verbindliche Plan-gegen-Ist-Abnahme (vor jeder „Fertig“-Meldung)
- Voll-Backup vor der ersten Änderung nach `sascha@100.114.8.45:/home/sascha/backups/agentsos-2026-12-05-pre-v3.tar.gz`.
- Central Station auf VPS bleibt unangetastet; nichts dauerhaft auf Annkon (§24); Plan-Kopie in `/srv/central-bauen/offene Arbeitsauftraege/` (§23).
- **Abnahme-Checkliste (alle 8 Punkte live auf `https://chat.sascha-kruss.de/` + Browser-Subagent geprüft):**
  - [ ] **A1 (Status-Blase):** Blase zeigt live Mikrofon-Zustand, Interim-Text, erkannten Text, `🧠 denkt…`, `🛠 Werkzeug: …`, `🔊 spricht…` und echte Fehler (kein verschlucktes `onerror`).
  - [ ] **A2 (Freies Zeichnen via echtem Tool-Call):** *„Mal mir ein rotes Herz auf die Leinwand“* → echtes `tool_call` (`draw_excalidraw` mit `freedraw`/`line`-Pfad in Rot), sichtbar auf Excalidraw & gespeichert in `board.excalidraw.json`.
  - [ ] **A3 (Kompletter Partner-Wechsel):** *„Wechsel mal zu JP / Gpee“* (per Text & Sprache) → wechselt komplett Inhalt, Avatar, Neon-Regenbogen-Leiste, Stimme und Chat auf Gpee (und zurück zu Claude / Antigravity).
  - [ ] **A4 (Leinwand leeren):** *„Mach die Leinwand sauber“* → leert Excalidraw sichtbar auf `0` Elemente.
  - [ ] **A5 (Webseite rechts öffnen):** *„Öffne mir Fliesen Pink“* → sucht & öffnet `/portfolio/gregor-pink-fliesenlegerei/` live rechts im Iframe ohne `X-Frame-Options`-Blockade.
  - [ ] **A6 (Dokument lesen & zeigen):** *„Was steht im v3-Plan?“* → liest das Dokument echt, zeigt es rechts und fasst es sprachlich zusammen.
  - [ ] **A7 (Echter CLI-Auftrag via Bühnen-Bus):** Ein über `agentsos-stage` / echten Agenten abgesetzter Befehl aktualisiert die laufende Bühne live per SSE ohne Reload.
  - [ ] **A8 (Layout & Hygiene):** Desktop (`1280×720`) + Handy (`390×844`) 0 Konsolenfehler, 0 fehlgeschlagene Requests, Editorial Gold unverändert sauber, Backup vorhanden, Commit & Push auf `https://github.com/Schoscha/claudeOS-`.

---

## 4. Kurze offene Entscheidungen vor deinem „Go“
1. **Stimmen-Engine:** Reicht dir die kostenlose **Neural-Edge-TTS** (mit Satz-Streaming + Barge-In) für v3, oder sollen wir **ElevenLabs** (wie in deinem `fullstack-agent` auf `laptopgross`) als optionale Premium-Stimme direkt mit vorsehen?
2. **Gemini Live Ring (`:8894`):** Soll Antigravity in v3 erstmal über unsere kostenlose Satz-Streaming-Stimme + Live-Ring-Optik laufen, oder möchtest du einen `GEMINI_API_KEY` für den nativen Gemini-Live-WebSocket einbinden?
3. **Sobald dein „Go“ kommt:** Backup → Umsetzung V1–V5 → vollständige Abnahme A1–A8 live im Browser → Commit & Push → Meldung erst, wenn alle 8 Haken grün sind.
