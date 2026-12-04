# Implementierungsplan: Claude OS (Jarvis-style Agentic Command Center)

- **Quelle:** YouTube-Video [*„The NEW Claude OS Is Disgustingly Good (Here's How To Build It)“*](https://www.youtube.com/watch?v=rS8NQr95Ddo) von **Chase AI** (18:31 Min.)
- **Vollständiges Transkript:** [TRANSKRIPT-rS8NQr95Ddo.md](file:///c:/Users/Neu/Documents/claudeOS/docs/TRANSKRIPT-rS8NQr95Ddo.md)
- **Erstellt am:** 2026-12-04
- **Status:** Entwurf zur Freigabe durch Sascha (nach REGELN.md §21 — Bauen erst nach Freigabe)
- **Ziel:** Aufbau eines persönlichen, 3-schichtigen Agentic OS (**Skill-Backbone + Obsidian Second Brain + Jarvis HUD Web-App & Obsidian-Plugin** mit Live-Voice, 1-Klick-Skill-Buttons, persistentem Terminal und Claude-Code/Codex-Umschaltung), sauber abgestimmt auf Saschas bestehende Infrastruktur.
- **Fertig-Kriterium:** Lokales Web-HUD (`127.0.0.1`) liest Live-Daten aus dem Obsidian-Vault, führt bis zu 10 Skills per Klick wahlweise über `claude -p` oder `codex exec` im Hintergrund aus, bietet ein persistentes Terminal sowie funktionierende Sprachsteuerung (OpenAI Realtime WebRTC und/oder lokal Whisper + Kokoro) und existiert optional als Obsidian-Plugin.

---

## 1. Architektur-Überblick aus dem Video

Das System besteht aus **3 Schichten** plus einer zentralen **Bridge** mit **3-Stufen-Router (JEV)**:

```mermaid
flowchart TD
    U["Eingabe: Sprache oder Klick"] --> FE1["Web-App: Jarvis HUD (127.0.0.1)"]
    U --> FE2["Obsidian-Plugin (im Vault)"]
    FE1 <-->|"Claude Code <-> Codex Toggle"| B["THE BRIDGE (Lokaler Server / Gehirn)"]
    FE2 <-->|"Claude Code <-> Codex Toggle"| B
    B <-->|"Hören & Sprechen"| V1["OpenAI Realtime API (WebRTC, Ephemeral Token)"]
    B <-->|"Lokaler Fallback"| V2["Lokal: Whisper (STT) + Kokoro (TTS)"]
    B --> JEV["JEV (3-Tier Model Router)"]
    JEV -->|"Tier 1: Regeln & gespeicherte Daten (0 KI, sofort)"| VLT["Obsidian Second Brain (Vault)"]
    JEV -->|"Tier 2: Schnelle Antwort (Haiku / Mini)"| B
    JEV -->|"Tier 3: Echte Arbeit (Headless / Terminal)"| AG["Claude Code (claude -p) / Codex (codex exec)"]
    AG <--> CON["Connectors: Mail, Kalender, Drive, YouTube, Skills"]
    AG -->|"Speichert Reports & Deliverables"| VLT
```

### Die 3 Schichten im Detail
1. **Schicht 1 — Skill-Backbone (wichtigster Hebel):** Alle Dashboard-Vitals, Morning Briefs, Kalender-Abfragen und Workflows stammen aus benutzerdefinierten Skills und zeitgesteuerten Automatisierungen. *„The voice is the easy part. The skills are where the power is.“*
2. **Schicht 2 — Obsidian Second Brain:** Zentraler Markdown-Speicher als „Ground Zero“ und Karte für Agenten. Im Video nach Karpathy-Layout (`raw/`, `wiki/`, `outputs/` + `index.md` auf jeder Ebene + `AGENTS.md` im Root statt nur `CLAUDE.md`, damit Claude Code, Codex und Antigravity gleichermaßen arbeiten können).
3. **Schicht 3 — Interface (Jarvis HUD + Obsidian-Plugin):**
   - **Dashboard:** Live-Anzeige von Markdown-Notizen (Top 3 Directives, Tagesplan/Schedule, Morning Intel, eigene KPIs/System Vitals, Claude Weekly Usage).
   - **Skill-Buttons (bis 10):** Ein Klick startet den Skill headless im Hintergrund (`claude -p` oder `codex exec`) und legt das Ergebnis als Notiz im Vault ab.
   - **Persistentes Terminal:** Eingebettetes Terminal direkt im Vault; Schließen des Tabs beendet den laufenden Agenten nicht.
   - **Voice-Modus:** OpenAI Realtime API über WebRTC (~5 ct/Min aktiv, ~2 ct/Min Standby, über ChatGPT-Abo-API-Credits abdeckbar) mit Kontext-Injection aus Daily Note & Morning Report — plus lokaler Offline-Modus über Whisper + Kokoro.

---

## 2. Machbarkeitsprüfung (Ist-Stand auf Saschas System)

| Baustein | Ampel | Geprüfter Ist-Stand / Quelle | Hinweis / Handlungsbedarf |
|---|---|---|---|
| **Claude Code CLI** | 🟢 | Lokal geprüft: `C:\Users\Neu\.local\bin\claude.exe` (`2.1.325`) | Sofort einsatzbereit für `claude -p` & Terminal |
| **Codex CLI** | 🟢 | Lokal geprüft: `C:\Users\Neu\AppData\Roaming\npm\codex.ps1` (`0.174.0`) | Sofort einsatzbereit für `codex exec` Toggle |
| **Node.js & Python** | 🟢 | Lokal geprüft: Node `v26.14.0`, npm `11.21.3`, Python `3.12.0` | Grundlage für lokalen Bridge-Server, Web-HUD & Obsidian-Plugin |
| **Skill-Bibliothek** | 🟢 | Lokal geprüft: `C:\Users\Neu\.claude\skills` (30 Skills), `C:\Users\Neu\.agents\skills` (1.534 Skills) | Riesen-Fundus vorhanden; Top-10-Auswahl & Kuration nötig |
| **Obsidian Second Brain** | 🟢 | VPS `/root/Second-Brain` + lokal gemountet unter `V:\` (73 Einträge) | Bestehende Struktur (`10-wissen`, `20-projekte`, …) bereits aktiv — Mapping statt doppeltem Vault empfohlen |
| **Central Station Cockpit** | 🟢 | VPS `/opt/projekte/central-station` (`https://central.sascha-kruss.de/main/`) | Entscheidung nötig: Eigenständige lokale App (`127.0.0.1`) oder spätere Einbindung in Central Station |
| **OpenAI Realtime API (Voice)** | 🟡 | Noch nicht geprüft (API-Key / Guthaben nicht ausgelesen) | Benötigt `OPENAI_API_KEY` in lokaler `.env` (bleibt strikt serverseitig) |
| **Lokale Voice (Whisper + Kokoro)** | 🟡 | Noch nicht geprüft, ob lokal oder auf Homeserver installiert | Optionaler kostenfreier Fallback nach Phase 3.4 |
| **Persistentes Terminal unter Windows** | 🟡 | Windows hat kein natives `tmux` | Lösung: Node-Backend mit `node-pty` hält PTY-Sessions serverseitig offen, Frontend verbindet sich per WebSocket (`xterm.js`) neu |
| **Connectors (Mail, Kalender, Social)** | 🟡 | Teils über bestehende MCPs/Skills vorhanden | Pro gewünschtem Dashboard-Widget konkret anbinden |

---

## 3. Phasenplan zur Umsetzung

### Phase 0: Projekt-Setup & Grundentscheidungen
- **Ziel:** Saubere Projektstruktur in `c:\Users\Neu\Documents\claudeOS` (nach REGELN.md §18) und geklärte Architektur-Parameter.
- **Wer:** Sascha (Entscheidung) + Agent (Setup).
- **Aufgaben:**
  1. Entscheidung klären: Welcher Vault (`V:\` = Second Brain oder neuer lokaler Test-Vault)? Standalone lokal (`127.0.0.1`) oder Anbindung an Central Station?
  2. Standard-Ordnerstruktur anlegen (`README.md`, `AGENTS.md`, `src/`, `config/`, `scripts/`, `docs/`, `tests/`, `data/`, `tmp/`).
  3. Konfigurationsschema `config/os.config.json` (Vault-Pfad, Skill-Verzeichnisse, Ports, aktive Panels, Modell-Tiers) definieren.
- **Fertig, wenn:** Ordnerstruktur steht, `os.config.json` validiert und alle offenen Entscheidungen sind dokumentiert.

---

### Phase 1: Schicht 1 — Skill-Backbone & Automatisierungen
- **Ziel:** Kuratierte Top-10-Skills und tägliche Basis-Automatisierungen, die echte Daten für das Dashboard liefern.
- **Wer:** Sascha (Tagesablauf-Input / Auswahl) + Agent (Skill-Erstellung & Test).
- **Aufgaben:**
  1. **Workflow-Inventur:** Saschas wiederkehrende Tages- und Wochenaufgaben erfassen (analog zum 10-Minuten-Voice-Dump im Video) und gegen vorhandene Skills in `C:\Users\Neu\.claude\skills` & `.agents\skills` abgleichen.
  2. **Top-10-Skill-Set definieren**, z. B.:
     - `PLAN TODAY` (Tagesfokus & Top 3)
     - `MORNING INTEL` (Tagesbriefing / News / Systemstatus)
     - `INBOX BRIEF` (Mail-Zusammenfassung)
     - `PROJECT STATUS` (Offene Aufträge aus `20-projekte/auftraege/`)
     - `DEEP RESEARCH` (Themen-Recherche mit Vault-Ablage)
     - `PULL METRICS` (Projekt-/Server-/Traffic-Kennzahlen)
     - `WEEKLY REVIEW` (Wochenrückblick aus Tagebuch & Vault)
     - + 3 individuelle Wunsch-Skills von Sascha.
  3. **Einzeltests:** Jeden Skill manuell per `claude -p` und `codex exec` testen, Output-Format (Markdown + Frontmatter) standardisieren.
  4. **Automatisierungen:** Wiederkehrende Skills (z. B. Morning Brief um 08:00) als geplante Jobs einrichten, damit Tier-1-Abfragen sofort aus gespeicherten Daten bedient werden.
- **Abhängigkeiten:** Phase 0.
- **Fertig, wenn:** Mindestens 5–10 Kern-Skills liefern reproduzierbar saubere Markdown-Outputs in definierte Vault-Ordner.

---

### Phase 2: Schicht 2 — Obsidian Second Brain & Agent-Navigation
- **Ziel:** Einheitliche, schnelle Navigation im Vault für alle Agenten (Claude Code, Codex, Antigravity) ohne bestehende Second-Brain-Struktur zu zerstören.
- **Wer:** Agent (Prüfung & Ergänzung nach Backup).
- **Aufgaben:**
  1. Bestehende Struktur in `V:\` (`/root/Second-Brain`) auf `index.md`-Karten und `AGENTS.md` prüfen.
  2. Klare Ablage-Konventionen für Claude-OS-Outputs festlegen (z. B. Daily Notes / Morning Brief / Skill-Outputs / Transkripte — wahlweise Karpathy-Bereiche `raw/`, `wiki/`, `outputs/` oder sauberes Mapping auf bestehende Ordner).
  3. Einheitlichen „Vault-Snapshot“-Reader spezifizieren (liest für Voice- & Dashboard-Kontext gezielt nur Today-Note, Top 3, Schedule, letzten Morning Report und Metriken — kompakt statt Voll-Dump).
- **Abhängigkeiten:** Phase 0.
- **Fertig, wenn:** Jeder Agent findet Daily Note, Morning Report, Metriken und Output-Ordner deterministisch über `os.config.json` und `index.md`.

---

### Phase 3: Schicht 3a — Lokales Jarvis HUD (Web-App auf `127.0.0.1`)
Umsetzung strikt in **4 testbaren Stufen** (Stop & Test nach jeder Stufe, genau wie im Video empfohlen):

#### Stufe 3.1: Bridge-Server & Live-Markdown-Dashboard
- **Aufgaben:**
  - Lokaler Backend-Server (Node.js/TypeScript oder Python FastAPI, strikt gebunden an `127.0.0.1`).
  - Live-Datei-Watcher auf den konfigurierten Vault-Pfaden (SSE/WebSocket-Updates).
  - Dark-HUD-Frontend: Top-Bar (`Claude Code` / `Codex` Toggle, Verbindungsstatus), Center-Status-Orb, Left Sidebar (Metriken/Vitals, Usage-Anzeige, Top 3 Directives), Right Sidebar (Schedule, Morning Intel).
  - **Read-Only-Garantie:** Keine Vault-Notiz wird ohne expliziten Klick verändert.
- **Fertig, wenn:** Dashboard startet lokal auf `127.0.0.1`, zeigt echte Live-Daten aus dem Vault und aktualisiert sich bei Dateiänderungen automatisch.

#### Stufe 3.2: Skill-Buttons & Dual-Backend-Runner (`claude -p` / `codex exec`)
- **Aufgaben:**
  - Konfigurierbare Leiste mit bis zu 10 Skill-Buttons + „Alle Skills“-Browser.
  - Job-Queue im Backend: startet `claude -p "<skill-prompt>"` oder (bei aktivem Toggle) `codex exec "<skill-prompt>"` als Hintergrundprozess.
  - Laufzeit-Anzeige, Status-Badge, Output-Vorschau im HUD und automatische Speicherung als Markdown-Notiz im Vault.
- **Fertig, wenn:** Ein Skill-Button läuft sowohl im Claude-Code- als auch im Codex-Modus erfolgreich durch und legt das Ergebnis lesbar im Vault ab.

#### Stufe 3.3: Persistentes eingebettetes Terminal
- **Aufgaben:**
  - Backend-Terminal-Manager mit `node-pty` (Startverzeichnis = Vault-Root).
  - Frontend-Terminal mit `xterm.js` (Multi-Tab, `+ New terminal`, `Terminals (N open)`).
  - **Persistenz:** Browser-Tab schließen trennt nur den WebSocket; der PTY-Prozess läuft serverseitig weiter und lässt sich jederzeit wieder anhängen.
- **Fertig, wenn:** `claude` startet im eingebetteten Terminal im Vault, ein gestarteter Befehl überlebt einen Browser-Reload/Tab-Schluss und liefert die Ausgabe nach Wiederverbinden.

#### Stufe 3.4: JEV 3-Tier-Router & Live-Voice (OpenAI Realtime + lokaler Fallback)
- **Aufgaben:**
  - **JEV-Router:** Klassifiziert Anfragen in:
    - *Tier 1:* Sofortantwort aus geladenem Vault-Snapshot (0 KI-Kosten).
    - *Tier 2:* Schnelle KI-Antwort über kleines, günstiges Modell (z. B. Claude Haiku / GPT-4o-mini).
    - *Tier 3:* Delegation an Claude Code / Codex im Hintergrund oder Terminal (inkl. Status-Rückmeldung).
  - **OpenAI Realtime WebRTC:** Lokaler Endpunkt `/api/voice/token` holt kurzlebiges Ephemeral-Token mit serverseitigem `OPENAI_API_KEY` (Key verlässt nie den Server). Session startet mit Vault-Snapshot als System-Kontext. UI zeigt Live-Dauer, geschätzte Kosten (`~$0.01`), Mute, End Call und Text-Fallback.
  - **Transkript-Logging:** Gesprächsverlauf wird optional als Markdown im Vault protokolliert.
  - **Optionaler lokaler Voice-Modus:** Umschalter auf `Whisper` (STT) + `Kokoro` (TTS) für 0-€-Offline-Betrieb.
- **Fertig, wenn:** Live-Sprachgespräch beantwortet eine Frage aus dem Morning Report mündlich (Tier 1/2) und delegiert einen Arbeitsauftrag („Erstelle ein One-Pager zu …“) erfolgreich an Claude Code (Tier 3).

---

### Phase 4: Schicht 3b — Obsidian-Plugin (Optional / Folgephase)
- **Ziel:** Identische Steuerung direkt in der Obsidian-Desktop-App (Orb in der linken Seitenleiste, Dashboard-Tab, Skill-Buttons, Terminal-Tab).
- **Wer:** Agent (Plugin-Build) + Sascha (Aktivierung in Obsidian).
- **Aufgaben:**
  - Obsidian-Community-Plugin-Gerüst (TypeScript + `esbuild`) gegen dieselbe lokale Bridge-API (`127.0.0.1`) bauen — keine doppelte Business-Logik!
  - Dashboard-View, Orb-Sidebar-View und Terminal-Tab anbinden.
- **Abhängigkeiten:** Phase 3 abgeschlossen & getestet.
- **Fertig, wenn:** Plugin lässt sich in Obsidian laden, spricht mit derselben Bridge wie das Web-HUD und löst Skills + Voice identisch aus.

---

### Phase 5: Packaging & Onboarding für Team / Kunden (Optional)
- **Ziel:** Wiederverwendbares Template-Repo für Dritte (wie im Video ab 17:02).
- **Aufgaben:**
  - Privates GitHub-Repo ohne persönliche Daten/Keys.
  - Geführtes Onboarding-Skript / Claude-Code-Setup-Prompt, der neue Nutzer durch Skill-Erstellung, Vault-Anlage und Konfiguration führt.
- **Abhängigkeiten:** Phase 3 (und optional 4) stabil im Alltag getestet.

---

## 4. Original-Prompts aus dem Video (1:1 Referenz)

### Prompt 1 — Web-App Interface (`build-the-interface.txt`, Video 16:27)
```text
Build me a local "Jarvis" dashboard for my AI operating system.
My Obsidian vault is at <PATH>. My skills are in ~/.claude/skills.
Look through both first, ask me which panels I want, and show me a plan.
Build in stages. Stop after each one so I can test it.

1. Dashboard: read my vault's Markdown live: today's top 3 and schedule,
   my latest morning report, and my metrics. Never edit a note unless I click.
2. Skill buttons: up to ten. Each runs a skill with Claude Code in the
   background (claude -p) and saves the result as a note. Add a toggle
   to run the same buttons on Codex (codex exec).
3. Terminal: an embedded terminal that opens Claude Code in my vault.
   Closing the tab must not stop the agent.
4. Live voice: OpenAI's Realtime API over WebRTC. My key stays on the
   local server, which gives the browser a short-lived token per call.
   Each call starts with today's note and morning report as context.
   Questions get answered out loud; real work gets handed to Claude Code.

Rules: runs on 127.0.0.1 only, no keys in the browser, dark HUD look,
and a README that explains how to start it.
```

### Prompt 2 — Obsidian-Plugin (Video 16:54)
```text
Here's the agentic OS we have in the web app. I want you to
create an Obsidian plugin equivalent that runs in the Obsidian app.
```

---

## 5. Risiken & Sicherheits-Leitplanken

| Risiko | Auswirkung | Gegenmaßnahme |
|---|---|---|
| **API-Key-Leak im Browser** | Unbefugte Nutzung / Kosten | Server läuft strikt auf `127.0.0.1`; `OPENAI_API_KEY` nur in `.env` (gitignored); Browser erhält ausschließlich kurzlebige Ephemeral-Tokens. |
| **Unkontrollierte Voice-Kosten** | ~5 ct/Min aktiv (~3 €/Std.) | Auto-Standby nach 20–30 Sek. Inaktivität, sichtbarer Live-Kostenzähler im HUD, harter Session-Timer und lokaler Whisper+Kokoro-Fallback. |
| **Latenz / Datei-Locks über SSHFS (`V:\`)** | Langsames Live-Watching auf Netzlaufwerk | Polling/Debouncing im File-Watcher oder gezieltes Lesen definierter Pfade statt rekursivem Full-Vault-Watch. |
| **Unbeabsichtigte Vault-Änderungen** | Datenverlust / Konflikte mit Syncthing/Git | Dashboard strikt Read-Only; Skill-Outputs landen ausschließlich in dedizierten Output-Ordnern; vor Änderungen an Bestandsnotizen Backup (REGELN.md §5). |
| **Doppelpflege neben Central Station** | Zwei Cockpits parallel | In Phase 0 bewusst entscheiden, ob Claude OS lokal für Desktop/Voice läuft und Daten über das gemeinsame Second Brain mit Central Station teilt. |

---

## 6. Offene Entscheidungen vor Baubeginn (Freigabe durch Sascha)

1. **Vault-Anbindung:** Soll Claude OS direkt auf dein bestehendes Second Brain (`V:\` / `/root/Second-Brain`) zugreifen *(Empfehlung — kein zweiter Vault)* oder zuerst gegen einen frischen Test-Vault in `c:\Users\Neu\Documents\claudeOS\data\vault` laufen?
2. **Umfang für den Start:** Erst **Phase 3 (Lokales Jarvis HUD auf `127.0.0.1`)** stufenweise bauen und testen *(Empfehlung)*, danach erst das Obsidian-Plugin (Phase 4) — oder direkt in Central Station integrieren?
3. **Voice-Startmodus:** Direkt mit **OpenAI Realtime API** (WebRTC, Key vorhanden?) starten oder zuerst **lokal (Whisper + Kokoro)**?
