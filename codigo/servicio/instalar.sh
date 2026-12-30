#!/bin/zsh
# Instala el servicio que mantiene encendida la aplicacion: arranca al iniciar sesion y se reinicia sola si se cae.
# No descarga nada. Para quitarlo: servicio/quitar.sh
set -e
B="$(cd "$(dirname "$0")/.." && pwd)"; N="com.tito.vozdetito.servidor"; D="$HOME/Library/LaunchAgents/$N.plist"; U="gui/$(id -u)"
if pgrep -f "obrero.py" > /dev/null; then echo "Hay un audio generandose. Espera a que termine y vuelve a intentarlo."; exit 1; fi
mkdir -p "$HOME/Library/LaunchAgents" "$B/registros"
sed "s|__BASE__|$B|g" "$B/servicio/servicio.plist" > "$D"
plutil -lint "$D" > /dev/null
launchctl bootout "$U/$N" 2>/dev/null || true
pkill -f "$B/.venv/bin/python app.py" 2>/dev/null || true      # la que se encendio a mano o desde la ventana
for i in {1..20}; do curl -s -m 1 -o /dev/null http://127.0.0.1:8798/lista || break; sleep 0.5; done
launchctl bootstrap "$U" "$D"
for i in {1..40}; do
  if [ "$(curl -s -m 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:8798/lista)" = "200" ]; then echo "Servicio instalado y respondiendo."; exit 0; fi
  sleep 1
done
echo "El servicio se instalo pero la aplicacion no responde. Revisa registros/app.log"; exit 1
