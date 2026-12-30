"""Laboratorio de Voz de Tito: pruebas a ciegas con voto en pantalla, aprendizajes e historial.

Regla: el orden de una prueba no sale de este archivo hasta que Tito vota ese punto.
Datos en lab/pruebas.json (definiciones) y lab/votos.json (cada voto, nunca se borra).
Se prueba con: .venv/bin/python lab.py
"""
import json, os, random, re, time
B = os.path.dirname(os.path.abspath(__file__)); L = os.path.join(B, "lab")
MUS = os.path.join(os.path.expanduser("~"), "Music", "Voz de Tito"); SAL = os.path.join(B, "salidas")
DRIVE = os.path.expanduser((json.load(open(_c, encoding="utf-8")) if os.path.exists(_c := os.path.expanduser("~/.config/voz-tito/carpetas.json")) else {}).get("drive") or os.path.join(B, "nube", "Clon de voz"))
FP, FV, FR = os.path.join(L, "pruebas.json"), os.path.join(L, "votos.json"), os.path.join(L, "resumen.md")
RAICES = {"M": MUS, "S": SAL}; EXT = (".mp3", ".wav", ".m4a")

SEMILLA = []   # esta copia empieza sin pruebas historicas


def _leer(f, d=None):
    try:
        with open(f, encoding="utf-8") as a: return json.load(a)
    except (OSError, ValueError): return d


def _guardar(f, x):
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f + ".tmp", "w", encoding="utf-8") as a: json.dump(x, a, ensure_ascii=False, indent=1)
    os.replace(f + ".tmp", f)


def sembrar():
    """Primera vez: carga las pruebas que ya existían y los votos que Tito dio por chat."""
    P, V = [], []
    for s in SEMILLA:
        o = _leer(os.path.join(B, "pruebas", s["orden"], ".orden.json"), {}) if s.get("orden") else {}
        pts = {}
        for k, var in o.items():
            m = re.fullmatch(r"(?:(.+) )?([A-E])", k); d = [os.path.join(MUS, s["carpeta"]), os.path.join(B, "pruebas", s["orden"])]
            f = next((x for x in (f"{c}/{n}.wav" for c in d for n in (k, f"Voz {k}")) if os.path.exists(x)), None)
            pts.setdefault(m[1] or "1", {})[m[2]] = dict(archivo=f, variante=str(var))
        puntos = [dict(nombre=n, opciones=dict(sorted(q.items()))) for n, q in sorted(pts.items())]
        P.append(dict(id=s["id"], titulo=s["titulo"], pregunta=s["pregunta"], fecha=s["fecha"], nombres=s.get("nombres", {}), puntos=puntos,
                      conclusion=s.get("conclusion", ""), origen="importada"))
        for i, q in enumerate(puntos):
            if s.get("votos") in q["opciones"]:
                V.append(dict(prueba=s["id"], punto=i, letra=s["votos"], variante=q["opciones"][s["votos"]]["variante"], nota="", cuando=s["fecha"], origen="voto dado por chat"))
    _guardar(FP, P); _guardar(FV, V)


def datos():
    if not os.path.exists(FP): sembrar()
    return _leer(FP, []), _leer(FV, [])


def vista():
    """Lo que ve la pantalla. 'revelado' solo existe en los puntos ya votados."""
    P, V = datos(); ult = {(v["prueba"], v["punto"]): v for v in V}; out = []
    for p in P:
        nom, pts = p.get("nombres", {}), []
        for i, q in enumerate(p["puntos"]):
            v = ult.get((p["id"], i))
            pts.append(dict(nombre=q["nombre"], letras=[dict(letra=l, hay=bool(o["archivo"] and os.path.exists(o["archivo"]))) for l, o in q["opciones"].items()],
                            voto=dict(letra=v["letra"], nota=v.get("nota", ""), cuando=v["cuando"][:10], origen=v.get("origen", "")) if v else None,
                            revelado={l: nom.get(o["variante"], o["variante"]) for l, o in q["opciones"].items()} if v else None))
        out.append(dict(id=p["id"], titulo=p["titulo"], pregunta=p.get("pregunta", ""), fecha=p["fecha"], conclusion=p.get("conclusion", ""), puntos=pts,
                        pendientes=sum(1 for x in pts if not x["voto"])))
    return out


def aprendizajes(vis):
    A = []
    for p in vis:
        c = {}
        for q in p["puntos"]:
            if q["voto"]: e = q["revelado"][q["voto"]["letra"]]; c[e] = c.get(e, 0) + 1
        n = sum(c.values()); orden = sorted(c.items(), key=lambda x: -x[1])
        if not n and not p["conclusion"]: continue
        if not n: ver = ""
        elif p["pendientes"]: ver = f"Parcial: faltan {p['pendientes']} por votar"
        elif len(orden) > 1 and orden[0][1] == orden[1][1]: ver = "Sin ganador claro"
        else: ver = f"Gana: {orden[0][0]} ({orden[0][1]} de {n})"
        A.append(dict(prueba=p["id"], titulo=p["titulo"], cuenta=[dict(etiqueta=e, votos=k) for e, k in orden], total=n, veredicto=ver, conclusion=p["conclusion"],
                      notas=[q["voto"]["nota"] for q in p["puntos"] if q["voto"] and q["voto"]["nota"]]))
    return A


def disponibles():
    A = []
    for r, d in RAICES.items():
        for f in (os.listdir(d) if os.path.isdir(d) else []):
            a = os.path.join(d, f)
            if f.lower().endswith(EXT) and not f.startswith(".") and os.path.isfile(a): A.append((os.path.getmtime(a), r, f))
    return [dict(ruta=f"{r}/{f}", nombre=os.path.splitext(f)[0], tipo=f.rsplit(".", 1)[-1].lower(), cuando=time.strftime("%d/%m %H:%M", time.localtime(t)),
                 lugar="Mis audios" if r == "M" else "Salidas del programa") for t, r, f in sorted(A, reverse=True)[:60]]


def nueva(c):
    P, _ = datos(); t = re.sub(r"\s+", " ", str(c.get("titulo", ""))).strip()[:80]; A = []
    for x in c.get("archivos", []):
        r, _, f = str(x).partition("/"); a = os.path.join(RAICES.get(r, B), f)
        if r not in RAICES or "/" in f or f.startswith(".") or not f.lower().endswith(EXT) or not os.path.isfile(a): raise ValueError("Uno de los audios ya no está")
        A.append((a, os.path.splitext(f)[0]))
    if not t: raise ValueError("Ponle un nombre a la prueba")
    if not 2 <= len(A) <= 5 or len({a for a, _ in A}) != len(A): raise ValueError("Elige de dos a cinco audios distintos")
    random.SystemRandom().shuffle(A); i = "p" + time.strftime("%Y%m%d-%H%M%S")
    if any(x["id"] == i for x in P): raise ValueError("Espera un segundo y vuelve a intentarlo")
    P.append(dict(id=i, titulo=t, pregunta=re.sub(r"\s+", " ", str(c.get("pregunta", ""))).strip()[:160], fecha=time.strftime("%Y-%m-%d"), nombres={},
                  puntos=[dict(nombre="1", opciones={"ABCDE"[k]: dict(archivo=a, variante=n) for k, (a, n) in enumerate(A)})], conclusion="", origen="creada en el Laboratorio"))
    _guardar(FP, P); return {"prueba": i}


def votar(c):
    P, V = datos(); p = next((x for x in P if x["id"] == str(c.get("prueba"))), None); i = c.get("punto"); l = str(c.get("letra"))
    if not p or not isinstance(i, int) or not 0 <= i < len(p["puntos"]) or l not in p["puntos"][i]["opciones"]: raise ValueError("Ese punto no existe")
    ya = any(v["prueba"] == p["id"] and v["punto"] == i for v in V)
    if ya and not c.get("cambiar"): raise ValueError("Ese punto ya tiene voto")
    V.append(dict(prueba=p["id"], punto=i, letra=l, variante=p["puntos"][i]["opciones"][l]["variante"], nota=re.sub(r"\s+", " ", str(c.get("nota", ""))).strip()[:200],
                  cuando=time.strftime("%Y-%m-%d %H:%M"), origen="voto corregido después de ver el orden" if ya else ""))
    _guardar(FV, V); resumen(); return {"ok": True}


def resumen():
    """Texto que leen Claude y ChatGPT. Nunca incluye el orden de lo que falta votar."""
    vis = vista(); R = ["# Laboratorio de voz: lo que Tito ha elegido", "",
                        f"Actualizado: {time.strftime('%Y-%m-%d %H:%M')}. Lo escribe la aplicación sola después de cada voto. Solo aparece el orden de lo ya votado.", ""]
    for a in aprendizajes(vis):
        R.append(f"## {a['titulo']}")
        if a["cuenta"]: R.append("Votos: " + "; ".join(f"{x['etiqueta']} {x['votos']}" for x in a["cuenta"]) + (f". {a['veredicto']}." if a["veredicto"] else "."))
        if a["conclusion"]: R.append("Conclusión: " + a["conclusion"])
        R += [f"Nota de Tito: {n}" for n in a["notas"]] + [""]
    pen = [f"{p['titulo']} ({p['pendientes']})" for p in vis if p["pendientes"]]
    t = "\n".join(R + ["Pendientes de voto: " + (", ".join(pen) if pen else "ninguna") + "."]) + "\n"
    os.makedirs(L, exist_ok=True)
    with open(FR, "w", encoding="utf-8") as f: f.write(t)
    try:
        if os.path.isdir(DRIVE):
            with open(os.path.join(DRIVE, "Laboratorio de voz.md"), "w", encoding="utf-8") as f: f.write(t)
    except OSError: pass
    return t


def get(h, u):
    if u in ("/lab", "/lab/"):
        with open(os.path.join(B, "lab.html"), "rb") as f: return h.r(f.read(), tipo="text/html; charset=utf-8")
    if u == "/lab/tema.css":
        with open(os.path.join(B, "tema.css"), "rb") as f: return h.r(f.read(), tipo="text/css; charset=utf-8")
    if u == "/lab/datos":
        vis = vista(); return h.r(dict(pruebas=vis, aprendizajes=aprendizajes(vis), audios=disponibles(), votos=len(datos()[1])))
    if m := re.fullmatch(r"/lab/audio/([a-z0-9_-]+)/(\d{1,2})/([A-E])", u):
        p = next((x for x in datos()[0] if x["id"] == m[1]), None)
        try: f = p["puntos"][int(m[2])]["opciones"][m[3]]["archivo"]
        except (TypeError, IndexError, KeyError): f = None
        if not f or not os.path.isfile(f): return h.r({}, 404)
        with open(f, "rb") as a: b = a.read()
        tipo = {"mp3": "audio/mpeg", "m4a": "audio/mp4"}.get(f.rsplit(".", 1)[-1].lower(), "audio/wav")
        if q := re.fullmatch(r"bytes=(\d+)-(\d*)", h.headers.get("Range", "")):
            a = int(q[1]); z = min(int(q[2] or len(b) - 1), len(b) - 1)
            if a <= z: return h.r(b[a:z + 1], 206, tipo, [("Content-Range", f"bytes {a}-{z}/{len(b)}"), ("Accept-Ranges", "bytes")])
        return h.r(b, tipo=tipo, extra=[("Accept-Ranges", "bytes")])
    h.r({}, 404)


def accion(a, c):
    if a == "votar": return votar(c)
    if a == "nueva": return nueva(c)
    raise ValueError("Acción desconocida")


if __name__ == "__main__":
    import tempfile
    L = tempfile.mkdtemp(); FP, FV, FR, DRIVE = f"{L}/pruebas.json", f"{L}/votos.json", f"{L}/resumen.md", f"{L}/no"
    assert vista() == [] and aprendizajes([]) == []
    print("lab.py: pruebas correctas; esta copia empieza sin pruebas")
