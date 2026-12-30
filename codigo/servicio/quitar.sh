#!/bin/zsh
# Quita el servicio. La aplicacion queda apagada; al abrir la ventana de Voz de Tito se enciende como antes.
N="com.tito.vozdetito.servidor"; D="$HOME/Library/LaunchAgents/$N.plist"
if pgrep -f "obrero.py" > /dev/null; then echo "Hay un audio generandose. Espera a que termine y vuelve a intentarlo."; exit 1; fi
launchctl bootout "gui/$(id -u)/$N" 2>/dev/null || true
[ -f "$D" ] && mv "$D" "$HOME/Library/LaunchAgents/desactivados/$N.plist.$(date +%Y%m%d%H%M%S)" 2>/dev/null || rm -f "$D"
echo "Servicio quitado."
