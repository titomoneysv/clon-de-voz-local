"""Aplicacion Voz de Tito. Solo atiende en esta Mac (127.0.0.1); nada sale a internet."""
import datetime, http.server, json, os, re, shutil, signal, subprocess, sys, threading, time
from comun import GD, GESTOS, NOMBRES, VOCES, diccionario, gestos, guardar, leer, usada, voces
from guion import leer_guion, llano
import lab, fabrica
B = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(B, "salidas", "proyectos"); PUERTO = 8798
EXP = os.path.join(os.path.expanduser("~"), "Music", "Voz de Tito")
HOSTS = {f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}"}
os.makedirs(P, exist_ok=True); trabajo = {"p": None, "id": None}; cerrojo = threading.Lock()


def ocupado():
    return trabajo["p"] is not None and trabajo["p"].poll() is None


V = os.path.join(B, "registros", "voces"); os.makedirs(V, exist_ok=True)
os.makedirs(os.path.join(B, "referencia"), exist_ok=True)   # en una instalacion nueva todavia no existe y ahi se guardan las grabaciones
TA = os.path.join(VOCES, "_taller"); os.makedirs(TA, exist_ok=True)
DRIVE = os.path.expanduser((leer(os.path.expanduser("~/.config/voz-tito/carpetas.json"), {}) or {}).get("drive") or os.path.join(B, "nube", "Clon de voz"))   # buzon y respaldos; la fija preparar.py --drive
BUZON, LISTOS, RB = f"{DRIVE}/Guiones por generar", f"{DRIVE}/Audios listos", os.path.join(B, "registros", "buzon.json")
# descripcion en ingles: es como mejor entiende el modelo que crea voces
RASGOS = {"hombre": "Adult man. ", "mujer": "Adult woman. ", "joven": "In the twenties. ", "adulta": "Around forty years old. ", "mayor": "Around sixty five years old. ", "grave": "Deep, low-pitched voice. ", "media": "Mid-range voice. ",
          "aguda": "Bright, higher-pitched voice. ", "calida": "Warm, close and friendly delivery.", "energica": "Lively, energetic and enthusiastic delivery.", "seria": "Calm, serious and trustworthy delivery.", "comica": "Playful, humorous delivery with big pitch changes."}


def lanzar(accion, i):
    d = V if accion == "aprender" else TA if accion in ("disenar", "copiar") else os.path.join(P, i)
    trabajo["p"] = subprocess.Popen([os.path.join(B, ".venv/bin/python"), "obrero.py", accion, d], cwd=B, start_new_session=True,
                                    stdout=open(f"{d}/registro.log", "w"), stderr=subprocess.STDOUT, env={**os.environ, "HF_HUB_OFFLINE": "1"})
    trabajo["id"] = i; fabrica.anotar_inicio(accion, i, trabajo["p"].pid)
    subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(trabajo["p"].pid)])  # que la Mac no se duerma a media generacion


def limpio(g):
    emos = {**leer(os.path.join(B, "emociones.json"), {}), **GESTOS}; L = []; v = str(g.get("voz") or "tito"); n = 6 if g.get("tomas") == 6 else 3
    if v != "tito" and v not in {x["id"] for x in voces()}: raise ValueError("Esa voz ya no existe; elige otra")
    for l in g["lineas"][:120]:
        t = re.sub(r"\s+", " ", str(l["texto"])).strip()[:300] or (GESTOS.get(l["emo"], ""))
        if t and l["emo"] in emos:
            k = l.get("toma"); L.append(dict(voz=v, emo=l["emo"], texto=t, pausa=min(3.0, max(0.0, float(l.get("pausa", .35)))),
                                             toma=k if isinstance(k, int) and 0 <= k < (15 if l["emo"] in GESTOS else n) else None))
    if not L:
        raise ValueError("Escribe al menos una frase")
    return dict(titulo=re.sub(r"[^\w .-]", "", str(g.get("titulo", "")))[:60].strip() or "Sin nombre", voz=v, lineas=L, tomas=n,
                realce=min(1.6, max(1.0, float(g.get("realce", 1)))), subir=min(3.0, max(0.0, float(g.get("subir", 0)))),
                ritmo=min(1.2, max(1.0, float(g.get("ritmo", 1)))))


def ficha(i):
    d = os.path.join(P, i)
    g, e = leer(f"{d}/guion.json"), leer(f"{d}/estado.json", {}); ev = leer(f"{d}/evaluacion.json", {})
    activo = ocupado() and trabajo["id"] == i
    if not activo and e.get("fase") in ("cargando", "generando", "revisando", "en cola"):
        q = fabrica.en_cola(i); e = {**e, "fase": "en cola", "puesto": q} if q else {**e, "fase": "detenido"}
    for l in g["lineas"]:
        if l["emo"] in GESTOS:
            l["opciones"] = [dict(archivo=os.path.basename(x), igual=1, gesto=True) for x in gestos(l["emo"])]; continue
        c = usada(l, d)
        l["opciones"] = [dict(ev[f"{c}_{k}"], archivo=f"{c}_{k}.wav") if f"{c}_{k}" in ev and os.path.exists(f"{d}/tomas/{c}_{k}.wav") else None for k in range(g["tomas"])]
    return dict(id=i, activo=activo, estado=e, **g)


def estado_taller():
    e = leer(f"{TA}/estado.json", {}); act = ocupado() and trabajo["id"] == "taller"
    if not act and e.get("fase") in ("cargando", "generando", "revisando"): e = {"fase": "error", "error": "Se detuvo antes de terminar"}
    return dict(activo=act, estado=e, candidatas=None if act else leer(f"{TA}/candidatas.json"))


def nombre_voz(nombre):
    nom = re.sub(r"[^\w .-]", "", str(nombre)).strip()[:40]; v = re.sub(r"[^a-z0-9]+", "-", llano(nom)).strip("-")
    if not v or v in ("tito", "mi-voz"): raise ValueError("Ponle otro nombre a la voz")
    if os.path.exists(f"{VOCES}/{v}"): raise ValueError("Ya hay una voz con ese nombre")
    return v, nom


def guardar_voz(k, nombre):
    C = leer(f"{TA}/candidatas.json"); x = next(z for z in C["lista"] if z["k"] == k); v, nom = nombre_voz(nombre)
    os.makedirs(f"{VOCES}/{v}"); shutil.copy(f"{TA}/c{k}.wav", f"{VOCES}/{v}/ref.wav")
    guardar(f"{VOCES}/{v}/voz.json", dict(nombre=nom, texto=x["texto"], origen=C["origen"], descripcion=C["descripcion"], creada=time.strftime("%Y-%m-%d"))); return v


def quitar_voz(v):
    os.makedirs(f"{VOCES}/_quitadas", exist_ok=True); shutil.move(f"{VOCES}/{v}", f"{VOCES}/_quitadas/{v}_{time.strftime('%Y%m%d%H%M%S')}")


def buzon():
    """Una vuelta: exporta lo que ya termino y empieza el siguiente guion recibido."""
    R = leer(RB, {}); os.makedirs(BUZON, exist_ok=True); os.makedirs(LISTOS, exist_ok=True)
    for k, x in R.items():
        if x["estado"] != "en proceso" or (ocupado() and trabajo["id"] == x["id"]): continue
        d = f"{P}/{x['id']}"; e = leer(f"{d}/estado.json", {})
        if e.get("fase") == "listo":
            try: n = fabrica.registrar(x["id"], "buzón")["nombre"] + ".mp3"   # a la Biblioteca, con numero, fecha y tema
            except Exception:
                t = leer(f"{d}/guion.json")["titulo"]; n = f"{t} {x['id'][4:6]}-{x['id'][6:8]} {x['id'][9:13]}.mp3"; os.makedirs(EXP, exist_ok=True); shutil.copy(f"{d}/final.mp3", f"{EXP}/{n}")
            shutil.copy(f"{d}/final.mp3", f"{LISTOS}/{n}"); x.update(estado="listo", audio=n)
        else: x.update(estado="error", error=e.get("error") or "Se detuvo; ábrelo en la aplicación y presiona Generar")
        guardar(RB, R)
    if ocupado(): return
    for f in sorted(os.listdir(BUZON)):
        a = f"{BUZON}/{f}"
        if f.lower().endswith((".gdoc", ".docx")) and f not in R:
            R[f] = dict(estado="ignorado", archivo=f, error="Es un documento de Google o Word. Debe ser un archivo .txt"); guardar(RB, R)
        if f.startswith(".") or not f.lower().endswith((".txt", ".md")): continue
        s = os.stat(a); k = f"{f}|{s.st_size}|{int(s.st_mtime)}"
        if k in R or time.time() - s.st_mtime < 5 or not 0 < s.st_size < 60_000: continue
        t = open(a, encoding="utf-8", errors="replace").read()
        if "guion para voz" not in llano(t[:400]): R[k] = dict(estado="ignorado", archivo=f, error="Le falta la primera línea: GUION PARA VOZ"); guardar(RB, R); continue
        g = leer_guion(t, list(leer(os.path.join(B, "emociones.json"), {})), voces())
        if not g["titulo"]: g["titulo"] = os.path.splitext(f)[0]
        try: g2 = limpio(g)
        except ValueError as e: R[k] = dict(estado="error", archivo=f, error=str(e)); guardar(RB, R); continue
        with cerrojo:
            if ocupado(): return
            i = time.strftime("%Y%m%d-%H%M%S"); d = os.path.join(P, i); os.makedirs(d); guardar(f"{d}/guion.json", g2); guardar(f"{d}/estado.json", {"fase": "en cola"}); lanzar("generar", i)
        R[k] = dict(estado="en proceso", archivo=f, id=i, avisos=g["avisos"]); guardar(RB, R); return


def vigila():
    while True:
        try: fabrica.vuelta(sys.modules[__name__]); trabajo["fabrica"] = None
        except Exception as e: trabajo["fabrica"] = f"{type(e).__name__}: {e}"[:200]
        try: buzon(); trabajo["buzon"] = None
        except Exception as e: trabajo["buzon"] = f"{type(e).__name__}: {e}"[:200]
        time.sleep(15)


class H(http.server.BaseHTTPRequestHandler):
    def r(self, x, cod=200, tipo="application/json; charset=utf-8", extra=()):
        b = x if isinstance(x, bytes) else json.dumps(x, ensure_ascii=False).encode()
        self.send_response(cod); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        for k, v in extra: self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS: return self.r({}, 403)
        u = self.path.split("?")[0]
        if u.startswith("/lab"): return lab.get(self, u)
        if u.startswith("/fab"): return fabrica.get(self, u, sys.modules[__name__])
        if u == "/": return self.r(open(os.path.join(B, "app.html"), "rb").read(), tipo="text/html; charset=utf-8")
        if u == "/grabar": return self.r(open(os.path.join(B, "grabador.html"), "rb").read(), tipo="text/html; charset=utf-8")
        if u == "/frases":
            F = leer(os.path.join(B, "frases.json")); return self.r(dict(frases=F, hechas=[f["id"] for f in F if os.path.exists(f"{B}/referencia/{f['id']}.wav")]))
        if u == "/voces":
            e = leer(f"{V}/estado.json", {}); act = ocupado() and trabajo["id"] == "aprender"
            return self.r(dict(emociones={k: NOMBRES.get(k, k.capitalize()) for k in leer(os.path.join(B, "emociones.json"), {})}, voces=[dict(id=x["id"], nombre=x["nombre"], origen=x.get("origen", ""), descripcion=x.get("descripcion", "")) for x in voces()], gestos={k: dict(nombre=v, hay=len(gestos(k))) for k, v in GESTOS.items()},
                               diccionario=diccionario(), aprendiendo=act, estado=e if act or e.get("fase") == "error" else {}))
        if u == "/taller": return self.r(estado_taller())
        if u == "/buzon": return self.r(dict(lista=list(leer(RB, {}).values())[-12:][::-1], error=trabajo.get("buzon"), nube=trabajo.get("nube")))
        if m := re.fullmatch(r"/voz/([a-z0-9-]+)\.wav", u):
            f = f"{VOCES}/{m[1]}/ref.wav" if m[1] != "tito" else f"{B}/referencia/emociones/platicando.wav"
            return self.r(open(f, "rb").read(), tipo="audio/wav") if os.path.exists(f) else self.r({}, 404)
        if m := re.fullmatch(r"/candidata/([0-2])\.wav", u):
            f = f"{TA}/c{m[1]}.wav"; return self.r(open(f, "rb").read(), tipo="audio/wav") if os.path.exists(f) else self.r({}, 404)
        if m := re.fullmatch(r"/gesto/([a-z]+_\d{1,2}\.wav)", u):
            return self.r(open(f"{GD}/{m[1]}", "rb").read(), tipo="audio/wav") if os.path.exists(f"{GD}/{m[1]}") else self.r({}, 404)
        if u == "/lista":
            L = [dict(id=i, titulo=(leer(f"{P}/{i}/guion.json") or {}).get("titulo"), fase=(leer(f"{P}/{i}/estado.json") or {}).get("fase"))
                 for i in sorted(os.listdir(P), reverse=True) if os.path.exists(f"{P}/{i}/guion.json")]
            return self.r(dict(proyectos=L[:30], ocupado=trabajo["id"] if ocupado() else None, carga=round(os.getloadavg()[0], 1)))
        if m := re.fullmatch(r"/proyecto/(\d{8}-\d{6})", u):
            return self.r(ficha(m[1])) if os.path.exists(f"{P}/{m[1]}/guion.json") else self.r({}, 404)
        if m := re.fullmatch(r"/audio/(\d{8}-\d{6})/((?:tomas/)?[a-z0-9_]+\.(?:wav|mp3))", u):
            f = f"{P}/{m[1]}/{m[2]}"
            if not os.path.exists(f): return self.r({}, 404)
            b = open(f, "rb").read(); tipo = "audio/mpeg" if f.endswith("mp3") else "audio/wav"
            if q := re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")):
                a = int(q[1]); z = min(int(q[2] or len(b) - 1), len(b) - 1)
                if a <= z: return self.r(b[a:z + 1], 206, tipo, [("Content-Range", f"bytes {a}-{z}/{len(b)}"), ("Accept-Ranges", "bytes")])
            return self.r(b, tipo=tipo, extra=[("Accept-Ranges", "bytes")])
        self.r({}, 404)

    def do_POST(self):
        o = self.headers.get("Origin", "").replace("http://", "")
        n = int(self.headers.get("Content-Length") or 0)
        if self.headers.get("Host") not in HOSTS or o not in HOSTS or n > 45_000_000: return self.r({}, 403)
        if m := re.fullmatch(r"/guardar/([a-z]\d+)", self.path):
            b = self.rfile.read(n); f = f"{B}/referencia/{m[1]}.wav"
            if b[:4] != b"RIFF" or m[1] not in {x["id"] for x in leer(os.path.join(B, "frases.json"))}: return self.r({}, 400)
            if os.path.exists(f):
                os.makedirs(f"{B}/referencia/tomas_anteriores", exist_ok=True); shutil.move(f, f"{B}/referencia/tomas_anteriores/{m[1]}_{datetime.datetime.now():%Y%m%d_%H%M%S}.wav")
            open(f, "wb").write(b); return self.r({"ok": True})
        if self.path == "/voz_subir":
            if not n: return self.r({"error": "El audio está vacío"}, 400)
            b = self.rfile.read(n)
            with cerrojo:
                if ocupado(): return self.r({"error": "Hay un audio en proceso; espera a que termine"}, 400)
                open(f"{TA}/subida.bin", "wb").write(b); guardar(f"{TA}/estado.json", {"fase": "cargando"}); lanzar("copiar", "taller")
            return self.r({"ok": True})
        if n > 300_000: return self.r({}, 403)
        try:
            c = json.loads(self.rfile.read(n) or b"{}")
            with cerrojo: self.r(self.accion(c))
        except (ValueError, KeyError, TypeError) as e:
            self.r({"error": str(e)}, 400)

    def accion(self, c):
        a, i = self.path.strip("/"), str(c.get("id") or "")
        if i and not re.fullmatch(r"\d{8}-\d{6}", i): raise ValueError("Proyecto no válido")
        if a.startswith("lab/"): return lab.accion(a[4:], c)
        if a.startswith("fab/"): return fabrica.accion(a[4:], c, sys.modules[__name__])
        d = os.path.join(P, i)
        if a == "aprender":
            if ocupado(): raise ValueError("Hay un audio en proceso; cuando termine, vuelve a presionar Terminar")
            lanzar("aprender", "aprender"); return {"ok": True}
        if a == "guion":
            return leer_guion(str(c["texto"])[:60000], list(leer(os.path.join(B, "emociones.json"), {})), voces())
        if a == "voz_disenar":
            if ocupado(): raise ValueError("Hay un audio en proceso; espera a que termine")
            x = re.sub(r"\s+", " ", str(c.get("detalle", ""))).strip()[:300]; q = [str(z) for z in c["rasgos"]]
            guardar(f"{TA}/pedido.json", dict(instruct="".join(RASGOS[z] for z in q) + (" " + x if x else ""), descripcion=", ".join(q) + (". " + x if x else "")))
            guardar(f"{TA}/estado.json", {"fase": "cargando"}); lanzar("disenar", "taller"); return {"ok": True}
        if a == "voz_guardar":
            return {"id": guardar_voz(int(c["k"]), c["nombre"])}
        if a == "voz_quitar":
            v = str(c["voz"])
            if v not in {x["id"] for x in voces()}: raise ValueError("Esa voz no existe")
            quitar_voz(v); return {"ok": True}
        if a == "ortografia":
            r = subprocess.run(["osascript", "-l", "JavaScript", "ortografia.js", str(c["texto"])[:12000]], cwd=B, capture_output=True, text=True, timeout=20)
            return {"palabras": json.loads(r.stdout or "[]")}
        if a == "diccionario":
            D = {re.sub(r"\s+", " ", str(k)).strip()[:40]: re.sub(r"\s+", " ", str(v)).strip()[:60] for k, v in c["palabras"].items()}
            guardar(os.path.join(B, "pronunciacion.json"), {k: v for k, v in D.items() if k and v}); return {"ok": True}
        if a == "detener":
            if ocupado(): fabrica.marcar(trabajo["id"], detenido=True); os.killpg(trabajo["p"].pid, signal.SIGTERM); trabajo["p"].wait(10)
            return {"ok": True}
        if a in ("generar", "mezclar"):
            espera = ocupado()   # con la Mac ocupada, un audio nuevo espera su turno en la cola y empieza solo
            if espera and (a == "mezclar" or trabajo["id"] == i): raise ValueError("Ya hay un audio en proceso; espera a que termine")
            g = limpio(c)
            if a == "generar" and not i:
                i = time.strftime("%Y%m%d-%H%M%S"); d = os.path.join(P, i); os.makedirs(d)
            guardar(f"{d}/guion.json", g); guardar(f"{d}/estado.json", {**leer(f"{d}/estado.json", {}), "fase": "en cola"})
            if espera: return {"id": i, "cola": fabrica.encolar(i)}
            fabrica.sacar(i); lanzar(a, i)
            return {"id": i}
        if a == "exportar":
            r = fabrica.registrar(i, "pantalla"); subprocess.run(["open", "-R", r["ruta"]]); return {"nombre": r["nombre"]}   # Biblioteca: numero, fecha y tema
        raise ValueError("Acción desconocida")

    def log_message(self, *a): pass


if __name__ == "__main__":
    fabrica.iniciar(sys.modules[__name__])
    threading.Thread(target=vigila, daemon=True).start()
    import nube
    threading.Thread(target=nube.vigila, args=(sys.modules["__main__"],), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *a: (nube.cerrar_tunel(), os._exit(0)))
    http.server.ThreadingHTTPServer(("127.0.0.1", PUERTO), H).serve_forever()
