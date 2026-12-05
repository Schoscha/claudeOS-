# Funktions-Reparatur- & Abnahmeplan: AgentsOS v2.5 (7 Punkte)

**Datum:** 2026-12-05
**Auslöser:** Reale Fehleranalyse aus `kontext.jsonl` (`12:28–12:33`) + Live-Prüfung.

## Geplante Fixes & Prüfpunkte (7/7 am 2026-12-05 live im Browser & über chat.sascha-kruss.de bestanden)
- [x] **F1 (Partner-Wechsel per Sprache & Text):** `"wechsel mal zu JP"`, `"Cloud Switch GP"`, `"mit JP reden"`, `"Geh zu Antigravity"`, `"Wechsel zu Claude"` schalten im Live-Browser komplett Avatar/Live-Ring, Leucht-Leiste, aktiven Button, Chat, Placeholder & Stimme um.
- [x] **F2 (Excalidraw Zeichnen & Leeren):** `"ein Kreis und ein Rechteck auf der Leinwand"` zeichnet sichtbar Ellipse + Box; `"ja mach mal die ganze Leinwand erstmal sauber"` leert die Leinwand sichtbar auf 0 Elemente; Race-Condition durch `loadProjectState(skipBoard=true)` beseitigt.
- [x] **F3 (Portfolio & Ausgabe Webseiten auf Zuruf rechts öffnen):** `"öffne mal bitte die Entwurfs Webseite für Fliesen pink"` öffnet `/portfolio/gregor-pink-fliesenlegerei/` live rechts im Iframe (`200 OK`, 0 `X-Frame-Options`, echte H1 `"Fliesen, Platten und Mosaik in Düsseldorf"`).
- [x] **F4 (Ehrliche Agenten-Prompts):** Verbot erfundener Slash-Befehle (`/switch`) + echte `UI_UPDATE`-Steuerung (`switch_partner`, `board_add`, `board_clear`, `open_url`).
- [x] **F5 (`do_HEAD` + `v2.5`-Badge + `no-store`):** `HEAD /` liefert `HTTP/2 200` (kein `501`), `Editorial Gold · v2.5` sichtbar.
- [x] **F6 (7-Szenarien-API-Test über `chat.sascha-kruss.de`):** Alle 7 realen Befehle aus `kontext.jsonl` bestanden (`ALL_7_SCENARIOS_PASSED`).
- [x] **F7 (Echter Live-Browser-Test):** Alle 7 Szenarien bei `0` Konsolenfehlern bestanden.
