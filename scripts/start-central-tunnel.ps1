# Startet den sicheren lokalen SSH-Tunnel zur Central-Station-API (127.0.0.1:8895)
# damit das Obsidian-Plugin "Claude OS HUD" alle Live-Daten & Knöpfe direkt nutzen kann.
Write-Host "Starte SSH-Tunnel: localhost:8895 -> sascha-kruss-1:127.0.0.1:8895 ..." -ForegroundColor Cyan
Write-Host "Fenster offen lassen, solange Obsidian Live-Daten von Central Station laden soll (Strg+C zum Beenden)." -ForegroundColor DarkGray
ssh -N -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes -L 127.0.0.1:8895:127.0.0.1:8895 sascha-kruss-1
