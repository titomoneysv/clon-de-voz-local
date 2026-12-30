#!/usr/bin/env python3
"""Paso 1 de la skill replicar-clon-de-voz: copia el programa a su carpeta y deja la configuracion minima.
No descarga, no instala y no sobreescribe nada.

    python3 preparar.py [--nombre "Voz de Ana"]   (sin --nombre se llama "Mi Voz") [--drive "/ruta/Mi unidad/Clon de voz"] [--destino RUTA]
"""
import argparse, glob, json, os, shutil, subprocess, sys

AQUI = os.path.dirname(os.path.abspath(__file__)); ORIGEN = os.path.join(AQUI, "codigo"); VIEJO = "Voz de Tito"
TEXTO = (".py", ".html", ".css", ".js", ".json", ".md", ".sh", ".swift", ".plist", ".txt")
EJECUTABLES = ("voz", "ventana/construir.sh", "servicio/instalar.sh", "servicio/quitar.sh")


def main():
    casa = os.path.expanduser("~"); normal = os.path.join(casa, "Projects", "voz-tito")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--nombre", default="Mi Voz", help="nombre visible del programa"); p.add_argument("--drive", help="carpeta de Google Drive para el buzon y los respaldos")
    p.add_argument("--destino", default=normal, help="carpeta del programa (por defecto ~/Projects/voz-tito)")
    a = p.parse_args(); d = os.path.abspath(os.path.expanduser(a.destino)); nombre = " ".join(a.nombre.split())
    if not nombre or any(c in nombre for c in '/\\:"\'<>|*?`$'): sys.exit("Ese nombre lleva signos que no sirven para una carpeta.")
    if not os.path.isdir(ORIGEN): sys.exit("No encuentro la carpeta codigo junto a este archivo.")
    if os.path.exists(d) and os.listdir(d): sys.exit("Ya existe " + d + " y no esta vacia. No se toca. Elige otro --destino o revisa esa carpeta.")
    os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copytree(ORIGEN, d, dirs_exist_ok=True)
    for f in EJECUTABLES: os.chmod(os.path.join(d, f), 0o755)
    cambiados = 0
    for r, _, fs in os.walk(d):
        for f in fs:
            if not (f.endswith(TEXTO) or f == "voz"): continue
            q = os.path.join(r, f); t = open(q, encoding="utf-8").read(); n = t
            if nombre != VIEJO: n = n.replace(VIEJO, nombre)
            if f == "main.swift" and d != normal: n = n.replace('let BASE = NSHomeDirectory() + "/Projects/voz-tito"', "let BASE = " + json.dumps(d, ensure_ascii=False))
            if n != t: open(q, "w", encoding="utf-8").write(n); cambiados += 1
    print("Programa copiado en", d, "| archivos ajustados:", cambiados)
    if a.drive:
        dr = os.path.abspath(os.path.expanduser(a.drive)); conf = os.path.join(casa, ".config", "voz-tito", "carpetas.json"); os.makedirs(os.path.dirname(conf), exist_ok=True)
        if os.path.exists(conf): shutil.copy(conf, conf + ".anterior")
        with open(conf, "w", encoding="utf-8") as f: json.dump({"drive": dr}, f, ensure_ascii=False, indent=1)
        os.makedirs(os.path.join(dr, "Guiones por generar"), exist_ok=True); print("Buzon y respaldos en:", dr)
    else:
        cand = [x for pat in ("Mi unidad", "My Drive") for x in glob.glob(os.path.join(casa, "Library", "CloudStorage", "GoogleDrive-*", pat))]
        print("Sin --drive: el buzon y los respaldos quedan dentro del programa, en la carpeta nube.")
        for x in cand: print('  Carpeta de Drive encontrada. Para usarla, borra el destino y repite con: --drive "' + os.path.join(x, "Clon de voz") + '"')
    try:
        g = ["git", "-C", d]; subprocess.run(g + ["init", "-q"], check=True)
        subprocess.run(g + ["add", "-A"], check=True); subprocess.run(g + ["-c", "user.name=Voz", "-c", "user.email=voz@local", "commit", "-q", "-m", "Instalacion inicial"], check=True)
        print("Historial de cambios iniciado (git).")
    except Exception as e:
        print("No se pudo iniciar el historial de cambios (git):", e)
    print("Sigue con el paso 2 de SKILL.md: crear el entorno con uv.")


if __name__ == "__main__":
    main()
