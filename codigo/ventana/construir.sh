#!/bin/zsh
# Compila la ventana propia de Voz de Tito en construir/Voz de Tito.app. No instala ni descarga nada.
set -e
cd "$(dirname "$0")/.."
A="construir/Voz de Tito.app"; T="construir/tmp"
mkdir -p construir
[ -e "$A" ] && mv "$A" "construir/anterior $(date +%H%M%S).app"
mkdir -p "$A/Contents/MacOS" "$A/Contents/Resources" "$T/i.iconset"
swiftc -O -o "$A/Contents/MacOS/VozDeTito" ventana/main.swift
cp ventana/Info.plist "$A/Contents/Info.plist"
swiftc -o "$T/icono" ventana/icono.swift
"$T/icono" "$T/i.png"
for s in 16 32 128 256 512; do
  sips -z $s $s "$T/i.png" --out "$T/i.iconset/icon_${s}x${s}.png" > /dev/null
  d=$((s * 2)); sips -z $d $d "$T/i.png" --out "$T/i.iconset/icon_${s}x${s}@2x.png" > /dev/null
done
iconutil -c icns "$T/i.iconset" -o "$A/Contents/Resources/VozDeTito.icns"
codesign --force --sign - "$A"
echo "Listo: $A"
