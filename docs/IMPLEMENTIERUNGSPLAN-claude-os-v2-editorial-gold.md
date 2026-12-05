# Implementierungsplan: Claude OS V2 — Editorial Gold Kommandozentrale (3-Partner-Verbund)

**Datum:** 2026-12-05
**Status:** Entwurf zur Freigabe durch Sascha (noch keine Code-Änderungen durchgeführt)
**Ziel-Server:** Homeserver `homeserver-omarchy` (`100.114.8.45`, `/home/sascha/Projects/claude-os/`)
**URL:** `https://homeserver-omarchy.tailec36ce.ts.net:8899/`
**Repo:** `https://github.com/Schoscha/claudeOS-` (lokal: `c:\Users\Neu\Documents\claudeOS`)
**Unberührt:** Central Station auf VPS `sascha-kruss-1` wird **nicht** verändert. Auf Annkon (`100.87.246.36`) wird **nichts dauerhaft gespeichert** (§24).

---

## 1. Verbindliche Design-Vorgabe (einzige Design-Quelle)

- **Design-System:** Ausschließlich **Editorial Gold** (identisch zu Obsidian `editorial-gold-dashboard` und VPS `/home/sascha-central/htdocs/central.sascha-kruss.de/claude-os/index.html`):
  - Hintergrund/Flächen: `#0e1217`, `#12161c`, `#141920`, `#1a2028`, `#222933`
  - Gold-Akzente: `#d4af37`, `#e6c978`, `#b5892d`
  - Champagner-Creme (Fokus-/Entscheidungskarte): `#f3ead8` → `#efe2c8` mit dunkler Schrift `#181c22`
  - Typografie: `EB Garamond` (Überschriften), `Inter` (Fließtext), `JetBrains Mono` (Labels/Kicker)
- **Durchgehende Leucht-Leiste ganz oben (`position: fixed; top: 0; z-index: 999`):**
  - Auf **jeder Seite und jedem Modal** in Claude OS immer sichtbar (3–4 px + weicher Glow).
  - Spiegelt live den Zustand des aktiven Partners/Rings (`bereit` ruhig · `hoert_zu` pulsierend · `denkt` fließend · `spricht` lebendig · `fehler` warnend).
  - **3 Farbwelten:**
    - **Antigravity:** bunt (sanfter Mehrfarb-Verlauf passend zum Live-Ring)
    - **Claude:** beige-orange (Champagner-Beige bis Claude-Orange `#e07a5f` / `#d97757`)
    - **Gpee:** Neon-Regenbogen (ähnlich Antigravity, aber kräftiger & leuchtender in Neon)

---

## 2. Architektur: Ein Plan = Eine Projekt-Session (100 % gemeinsamer Kontext)

Jeder Plan entspricht genau **einer Projekt-Session** mit einem eigenen Ordner auf dem Homeserver unter `/home/sascha/Projects/claude-os/data/projekte/<projekt-slug>/`:

```text
/home/sascha/Projects/claude-os/data/projekte/<projekt-slug>/
├── PROJEKT.md                 # Plan, Ziel, Status, Fakten-Zusammenfassung
├── kontext.jsonl              # EIN gemeinsames Unterhaltungslog für ALLE 3 Partner
├── entscheidungen.json        # Offene & erledigte Themen + Entscheidungs-Karten (Fakten + Lösung)
├── board.excalidraw.json      # Gemeinsames Excalidraw-Whiteboard (Sascha + alle 3 Agenten)
├── chats/
│   ├── claude.json            # UI-Chat-Ansicht für Partner Claude
│   ├── gpee.json              # UI-Chat-Ansicht für Partner Gpee
│   └── antigravity.json       # UI-Chat-Ansicht für Partner Antigravity
├── views/                     # STRENG ISOLIERT: jeder Agent ändert NUR seine eigene Datei!
│   ├── claude.json            # Rechte Ansicht von Claude
│   ├── gpee.json              # Rechte Ansicht von Gpee
│   └── antigravity.json       # Rechte Ansicht von Antigravity
└── dateien/                   # Bilder, Skizzen, Daten des Projekts
```

### Wie das gemeinsame OS-Wissen + private Themen funktionieren
1. **Zwei klare Sichtbarkeiten pro Projekt/Thema:**
   - **Standard — `OS-Wissen (alle 3)`:** Das gemeinsame Wissen des Betriebssystems. Jede Nachricht aus dem Claude-, Gpee- und Antigravity-Chat wird in `kontext.jsonl` protokolliert; alle 3 Partner teilen exakt denselben Unterhaltungskontext, dieselben Entscheidungen und dasselbe Excalidraw-Board.
   - **Optional — `Privat (nur dieser Partner)` (Themen ohne die anderen Agenten):** Ein Thema/Projekt kann gezielt auf **nur einen Partner** gestellt werden (z. B. *Nur Claude*, *Nur Gpee* oder *Nur Antigravity*). In diesem Fall lesen und schreiben die anderen beiden Agenten dort **nichts** — `server.py` filtert private Projekte strikt auf den gewählten Partner.
2. **Schreiben (bei OS-Wissen):** Jede Nachricht von Sascha oder einem der 3 Partner (`claude`, `gpee`, `antigravity`) — egal ob per Sprache oder Text — wird gleichzeitig gespeichert in:
   - `chats/<partner>.json` (eigene Chat-Ansicht pro Partner-Seite) **UND**
   - `kontext.jsonl` (mit Zeitstempel, `partner`, `rolle`, `text`, `stimmung`, `entscheidung_ref`).
3. **Lesen (100 % identisches OS-Wissen):** Sobald einer der 3 Partner in einem gemeinsamen Projekt antwortet, injiziert `server.py` automatisch denselben gemeinsamen Kontext aus demselben Projekt-Ordner (`PROJEKT.md`, `kontext.jsonl`, offene `entscheidungen.json`, Zusammenfassung von `board.excalidraw.json`). Bei einem **privaten Thema** erhält ausschließlich der gewählte Partner diesen Kontext.
4. **Projekt-/Session-Wechsel oben in der Leiste:**
   - Auswahl-Dropdown in der Topbar (`Aktives Projekt / Plan` + `+ Neues Projekt`, direkt wählbar: `OS-Wissen (alle 3)` oder `Privat (ohne andere Agenten)`).
   - Bestehende Pläne aus dem Second Brain (`/root/Second-Brain/20-projekte/auftraege/`) können direkt als Projekt-Session geöffnet werden.

---

## 3. Die 3 Partner-Seiten (Links: Avatar / Ring + eigener Chat)

Oben rechts: 3 Partner-Knöpfe **`Claude`** · **`Gpee`** · **`Antigravity`**.

| Partner | Linkes Zentrale-Feld | Persona & Stimme (keine mechanische Stimme) | Hintergrund-Engine |
|---|---|---|---|
| **Claude** | **Claude-Figur** (orange-rote Pixel-Figur) **immer in realistischer Umgebung** — 6 vorab erzeugte Stimmungsbilder auf Homeserver, weicher sofortiger Wechsel | Ruhig, präzise, sachlich. **Gemini Live Native Audio** (`Orus` / `Charon`) über VPS `editorial-gold-live` (`:8894`) — echtes Deutsch mit natürlicher Betonung & Pausen | `claude`-Profil (konfigurierbar im FCC Admin) |
| **Gpee** | **Gpee fotorealistischer Avatar in Schaltzentrale** (basierend auf ihrem Bild) — 6 vorab erzeugte Stimmungsbilder auf Homeserver, weicher sofortiger Wechsel | Nimmt die Gpee-Rolle/Persona an: lebendig, direkt, charmant. **Gemini Live Native Audio** (`Aoede` / `Leda`) — echtes Deutsch mit **Lachen, Kichern & realen Zwischengesten** | `codex`-Profil (konfigurierbar im FCC Admin) |
| **Antigravity** | **Live-Ring** (`/live-ring/ring.html`, direkt eingebettet) | Direktes Live-Gespräch über **Gemini Live Native Audio** (`Zephyr` / `Puck`) im Live-Ring + gemeinsamer Projekt-Kontext | `antigravity`-Profil + Live-Ring |

### Stimmungsbilder (Option 1 + 2, kein träges Live-Neugenerieren)
- **6 Stimmungen je Avatar** (gespeichert auf Homeserver unter `/home/sascha/Projects/claude-os/src/static/avatars/{claude,gpee}/`):
  1. `bereit.webp` (ruhig, aufmerksam)
  2. `hoert_zu.webp` (zugewandt, aktiv hörend)
  3. `denkt.webp` (nachdenklich, fokussiert)
  4. `arbeitet.webp` (am Code / Schaltpult / Werkzeug)
  5. `freut_sich.webp` (lächelnd / begeistert / zwinkernd)
  6. `warnung.webp` (ernst, prüfend bei Fehler/Risiko)
- **Erstellung:** Einmalig fotorealistisch erzeugt (Referenzbild Gpee + Claude-Figur in realistischen Umgebungen). Bei Nutzung von Annkon-GPU (ComfyUI) werden Bilder sofort auf den Homeserver übertragen und auf Annkon **nicht** gespeichert (§24).
- **Umschaltung:** Jede Antwort liefert ein Stimmungs-Tag (`[mood:freut_sich]`, aus dem sichtbaren Text entfernt) → Avatar blendet in `< 200 ms` weich über.

---

## 4. Rechte Spalte: Interaktive Entscheidungs-, Informations- & Bedienanzeige

### 4.1 Standardansicht: „Was steht an?“ (entscheidungsbereit & lernend)
- **Prinzip:** Agenten recherchieren vorab und präsentieren fertige Fakten + Lösungsvorschlag — **Sascha entscheidet nur**.
- **Aufbau jeder Karte (sofort klickbar):**
  - **Titel & Projektbezug** + Priorität / Status (`offen`, `wartet auf Entscheidung`, `erledigt`)
  - **Kurze Fakten** (max. 2–3 prägnante Stichpunkte)
  - **Empfohlene Lösung** (1 Satz)
  - **Sofort-Aktionen direkt auf der Karte:** z. B. `[✓ Freigeben & Ausführen]`, `[Option B]`, `[Später]`, `[✓ Erledigt]` — ein Klick löst die Aktion direkt aus und schreibt das Ergebnis ins gemeinsame `kontext.jsonl`.
- **Während einer Erklärung im Gespräch:** Der aktive Agent kann die rechte Fläche live mit relevanten **Bildern, Tabellen, Vergleichen, Code-Ausschnitten oder Entscheidungs-Karten** bespielen.

### 4.2 Agenten-eigene, selbstoptimierbare View (streng isoliert!)
- Jeder Agent hat **nur Schreibrecht auf seine eigene View-Datei** (`views/<agent>.json`):
  - `GET /api/projects/<slug>/view/<agent>` → liest die aktuelle rechte View dieses Agenten.
  - `POST /api/projects/<slug>/view/<agent>` → prüft strikt `caller_agent == target_agent` (kein Agent kann die View eines anderen ändern!).
- **Erlaubte Bausteine (alle im Editorial-Gold-Design gerendert):**
  - `decision_card` (Frage, Fakten, Lösung, klickbare Entscheidungs-Buttons)
  - `task_list` (klickbare Aufgaben mit Direkt-Erledigen)
  - `media_panel` (Bilder, Vorschauen, Diagramme während der Erklärung)
  - `data_table` / `metric_row` (kompakte Kennzahlen & Vergleiche)
  - `action_bar` (direkte Bedienknöpfe für den aktuellen Arbeitsschritt)
  - `excalidraw_focus` (blendet das interaktive Whiteboard in den Vordergrund)
- **Selbstoptimierung:** Der Agent lernt aus Saschas Klicks/Entscheidungen (z. B. welche Themen erledigt oder nach oben priorisiert wurden) und ordnet/verdichtet seine eigene View automatisch.

### 4.3 Interaktives Excalidraw (Sascha + alle 3 Agenten)
- Eingebettete **Excalidraw-Arbeitsfläche** direkt rechts (als Reiter `Whiteboard` + per Button/Agenten-Befehl groß schaltbar).
- **Bidirektionale API:**
  - `GET /api/projects/<slug>/board` → liefert das aktuelle Excalidraw-JSON (alle Elemente, Texte, Boxen, Pfeile), sodass Claude, Gpee und Antigravity genau „sehen“, was Sascha gezeichnet hat.
  - `POST /api/projects/<slug>/board/patch` → erlaubt dem aktiven Agenten, neue Elemente (Boxen, Pfeile, Beschriftungen, Gruppierungen, Bilder) hinzuzufügen oder zu aktualisieren, ohne Saschas Zeichnung zu zerstören (Autosave in `board.excalidraw.json`).

### 4.4 Bestehende Werkzeuge bleiben 100 % erhalten
- Reiter **`System & Aktionen`** rechts: Verbund-Vitals (VPS · Homeserver · Annkon GPU + Gold-Sparklines), aktive Auftrags-Pläne aus dem Second Brain, geteilter **Landing-Page-Button** (Eingabefeld / Per Stimme → VPS `motion-jobs`), `+ Neuer Knopf`, `tmux`-Terminal-Drawer (`/terminal/t/`) und `FCC Admin` (`/admin`).

---

## 5. Umsetzungs-Etappen & Prüfkriterien

| Etappe | Inhalt | Prüfung (Abnahme) |
|---|---|---|
| **Etappe 1** | **Projekt-Session-Backend & gemeinsamer Kontext** in `server.py` (`/api/projects/*`, `kontext.jsonl`, `chats/<partner>.json`, `entscheidungen.json`, isolierte `views/<agent>.json`, `board.excalidraw.json`) | Nachricht im Claude-Chat ist sofort im Gpee- und Antigravity-Kontext sichtbar; `POST /api/projects/<slug>/view/gpee` durch `claude` wird mit `403` geblockt |
| **Etappe 2** | **Avatare (6+6 Stimmungsbilder) & Gemini-Live-Stimmen:** 6 fotorealistische Gpee-Bilder (Schaltzentrale) + 6 realistische Claude-Figur-Bilder auf Homeserver erzeugen/ablegen; Gemini-Live-Anbindung mit eigenen Stimmen & Emotionen je Partner | Alle 12 Bilder laden `200 OK` vom Homeserver; Stimmungswechsel blendet `< 200 ms` weich um; deutsche Sprachausgabe menschlich mit Emotionen, null mechanisch |
| **Etappe 3** | **Editorial-Gold UI V2:** Durchgehende Leucht-Leiste (Antigravity bunt · Claude beige-orange · Gpee Neon-Regenbogen), 3 Partner-Seiten mit eigenem Chat, Projekt-Umschalter, rechte Entscheidungs- & Bedienanzeige („Was steht an?“) + Agent-View-Renderer | Visuelle Prüfung aller 3 Partner-Seiten, Leucht-Leiste auf jeder Ansicht/Modal sichtbar, Entscheidungs-Karte per Klick erledigbar |
| **Etappe 4** | **Interaktives Excalidraw + End-to-End-Abnahme + GitHub Push:** Excalidraw rechts eingebunden, bidirektionale Board-API getestet (Sascha zeichnet → Agent liest → Agent ergänzt), alle bestehenden Funktionen (Landingpage, Vitals, Terminal, FCC Admin) verifiziert, Commit & Push nach `https://github.com/Schoscha/claudeOS-` | `node --check`, API-Tests, Live-Browser-Check auf `https://homeserver-omarchy.tailec36ce.ts.net:8899/`, sauberer Push auf GitHub |

---

## 6. Nächster Schritt
Wartet auf **Saschas Freigabe („Go“)** oder Änderungswünsche zu diesem Plan. Erst nach Freigabe startet Etappe 1.
