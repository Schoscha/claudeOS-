# Behebungs- & Abnahmeplan: AgentsOS (12 Punkte)

**Datum:** 2026-12-05
**URLs:** `https://chat.sascha-kruss.de/` · `https://homeserver-omarchy.tailec36ce.ts.net:8899/`
**Repo:** `https://github.com/Schoscha/claudeOS-`

## Checkliste (alle 12 Punkte am 2026-12-05 gegen Live-Instanz Desktop 1280×720 + Mobile 390×844 geprüft)
- [x] **P1 (Mobile Pager):** `#mobilePager` als feste schmale Bottom-Leiste (`40px`, `y=804..844`) — 0 px Überlappung mit Header, Tabs oder `.left-dock` (`bottom=801px`)
- [x] **P2 (Mobile Eingabefeld):** `.left-dock` auf Handy 2-zeilig — `#quickInput` `301.2 px` breit (`≥ 220 px`)
- [x] **P3 (Mobile Header):** `.topbar` auf Handy `72.3 px` hoch (vorher `179.7 px`)
- [x] **P4 (Mobile Kachel-Paging):** `100vw` (`390 px`) Vollbild-Kacheln — 0 px Nachbarkachel-Blitzer beim Swipen
- [x] **P5 (Desktop Scroll-Snap):** `scroll-snap-type: y proximity` + mittiger `▲ Menü`-Button (`x=632 px`, 0 px Überlappung), Mausrad scrollt sauber zurück zum Header
- [x] **P6 (Desktop Kachel-Höhe):** Beide Kacheln auf allen 4 Reitern exakt `700 px vs 700 px` (`heightDiff: 0`)
- [x] **P7 (Rechte Kopfzeile 1-zeilig):** `⚡ An <Agent>` nur beim Reiter `Excalidraw` sichtbar
- [x] **P8 (Kontrast Badges):** Partner-Badges in `Offen` dunkel (`#181c22`) auf warmem Gold-Hintergrund
- [x] **P9 (Chat-Verlauf & Placeholder):** Kurzer Placeholder (`Frag Claude…`) + `💬`-Knopf öffnet kompaktes Editorial-Gold-Chat-Panel innerhalb der linken Kachel
- [x] **P10 (Universelle Live-Anzeige):** `📄 Live` zeigt Dokumente (Markdown), Webseiten/URLs (`0,17 s`), Bilder & isolierte Agenten-Views
- [x] **P11 (Excalidraw-Persistenz):** Gespeicherte & gezeichnete Elemente bleiben nach `F5` vollständig erhalten
- [x] **P12 (Gpee-Latenz):** Gpee antwortet über `freellmapi` in `2,69 s` (vorher `11,08 s`; `codex-vps` weiter im FCC Admin wählbar)
