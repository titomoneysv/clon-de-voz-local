"""Fabrica de audios (30 dic 2026): cola de trabajos, biblioteca numerada, medidores, salud y respaldo del codigo.

app.py le pasa lo que empieza con /fab y llama a vuelta(A) cada 15 segundos desde su vigia; A es el propio app.py.
Nada de aqui genera voz: solo ordena, mide, avisa y guarda. Prueba interna: .venv/bin/python fabrica.py
"""
import glob, html, json, os, re, shutil, subprocess, threading, time, zipfile
from comun import GESTOS, guardar, leer

B = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(B, "registros"); P = os.path.join(B, "salidas", "proyectos")
MUS = os.path.join(os.path.expanduser("~"), "Music", "Voz de Tito"); BIB = os.path.join(MUS, "Fábrica de audios")
RESP = None                       # carpeta del respaldo diario del codigo; la fija iniciar()
GRAB = [os.path.join(B, x) for x in ("referencia", "voces", os.path.join("registros", "voces"))]   # grabaciones y voces: se copian aparte cuando cambian
DISCO_AVISO, DISCO_ALTO = 15, 8   # GB libres: avisar / no empezar audios de la cola
INICIO = time.time(); candado = threading.Lock(); marca = {"latido": 0}


def F(n): return os.path.join(R, n)   # cola.json, trabajo.json, biblioteca.json, salud.json, medidores.jsonl


def medir(**k):
    with open(F("medidores.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps({"hora": round(time.time()), **k}, ensure_ascii=False) + "\n")


def avisar(t):
    """Aviso de macOS. Si falla, no pasa nada."""
    try: subprocess.Popen(["/usr/bin/osascript", "-e", "display notification " + json.dumps(str(t)[:180], ensure_ascii=False) + ' with title "Voz de Tito"'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError: pass


def libre_gb(): return shutil.disk_usage(os.path.expanduser("~")).free / 1e9


# ---------- cola: audios que esperan turno; no se pierde si la aplicacion se reinicia ----------
def cola(): return leer(F("cola.json"), [])


def en_cola(i):
    """Puesto del proyecto si espera turno (1 = el siguiente); None si no espera."""
    e = [x["id"] for x in cola() if x["estado"] == "espera"]
    return e.index(i) + 1 if i in e else None


def encolar(i):
    C = cola()
    if not any(x["id"] == i and x["estado"] in ("espera", "en curso") for x in C):
        C.append(dict(id=i, estado="espera", puesto=round(time.time()), intentos=0)); guardar(F("cola.json"), C)
    return en_cola(i)


def marcar(i, **k):
    C = cola()
    for x in C:
        if x["id"] == i and x["estado"] in ("espera", "en curso"): x.update(k)
    viva = [x for x in C if x["estado"] in ("espera", "en curso")]
    guardar(F("cola.json"), [x for x in C if x["estado"] not in ("espera", "en curso")][-30:] + viva)


def sacar(i):
    """Quita de la espera un proyecto: porque se quito a mano o porque ya empezo por otro lado."""
    C = cola(); n = [x for x in C if not (x["id"] == i and x["estado"] == "espera")]
    if len(n) != len(C): guardar(F("cola.json"), n)
    return len(n) != len(C)


# ---------- trabajo en marcha: se anota para medirlo y para no perderlo en un reinicio ----------
def vivo(pid):
    try: os.kill(int(pid), 0)
    except (OSError, TypeError, ValueError): return False
    return "obrero.py" in subprocess.run(["/bin/ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout


class Adoptado:
    """Un trabajo que seguia vivo cuando la aplicacion se reinicio: se le sigue la pista por su numero de proceso."""
    def __init__(self, pid): self.pid = int(pid)
    def poll(self): return None if vivo(self.pid) else 0
    def wait(self, timeout=None):
        t = time.time()
        while vivo(self.pid):
            if timeout is not None and time.time() - t > timeout: raise subprocess.TimeoutExpired("obrero.py", timeout)
            time.sleep(.3)
        return 0


def anotar_inicio(accion, i, pid):
    guardar(F("trabajo.json"), dict(pid=pid, id=i, accion=accion, inicio=time.time()))


def cerrar(T):
    """El trabajo anotado ya no corre: guarda el medidor, avisa y actualiza la cola."""
    i, d, fin = T["id"], os.path.join(P, str(T["id"])), time.time()
    try: os.remove(F("trabajo.json"))
    except OSError: pass
    if T.get("accion") != "generar" or not os.path.exists(f"{d}/guion.json"): return
    e, g = leer(f"{d}/estado.json", {}), leer(f"{d}/guion.json", {}); fase = e.get("fase"); hecho = fase in ("listo", "error")
    fr = sum(l["emo"] not in GESTOS for l in g.get("lineas", [])); nuevas = sum(os.path.getmtime(f) >= T["inicio"] - 1 for f in glob.glob(f"{d}/tomas/*.wav"))
    pro = round((e.get("hora", fin) if hecho else fin) - T["inicio"]); au = e.get("duracion") if fase == "listo" else None
    comp = bool(fr) and nuevas >= fr * g.get("tomas", 3)   # se generaron todas las tomas en esta corrida: sirve para medir velocidad
    medir(tipo="trabajo", id=i, titulo=g.get("titulo"), fase=fase, proceso=pro, audio=au, frases=fr, calidad=g.get("tomas"), tomas_nuevas=nuevas,
          completo=comp, velocidad=round(pro / au, 1) if comp and au and au >= 20 else None, carga=round(os.getloadavg()[0], 1))
    x = next((x for x in cola() if x["id"] == i and x["estado"] == "en curso"), None)
    if x:
        if fase == "listo": marcar(i, estado="listo", fin=round(fin))
        elif fase == "error": marcar(i, estado="error", error=e.get("error") or "No terminó", fin=round(fin))
        elif x.get("detenido"): marcar(i, estado="detenido", fin=round(fin))
        elif x.get("intentos", 0) < 3: marcar(i, estado="espera")   # se corto sin aviso: vuelve a la fila y continua donde quedo
        else: marcar(i, estado="error", error="Se detuvo tres veces sin terminar", fin=round(fin))
    if pro > 90 and hecho: avisar(("Listo: " if fase == "listo" else "No se pudo terminar: ") + str(g.get("titulo") or "audio"))


def vuelta(A):
    """Cada 15 segundos: cierra el trabajo que termino, empieza el siguiente de la cola y revisa la salud."""
    with A.cerrojo:
        T = leer(F("trabajo.json"))
        if T and not A.ocupado(): cerrar(T); T = None
        if not A.ocupado():
            for x in cola():   # quedo marcado en curso sin proceso (un corte raro): vuelve a esperar
                if x["estado"] == "en curso" and not T: marcar(x["id"], **(dict(estado="espera") if x.get("intentos", 0) < 3 else dict(estado="error", error="Se detuvo tres veces sin terminar", fin=round(time.time()))))
            s = next((x for x in cola() if x["estado"] == "espera"), None)
            if s and not os.path.exists(os.path.join(P, s["id"], "guion.json")): marcar(s["id"], estado="error", error="Ese proyecto ya no existe", fin=round(time.time()))
            elif s and libre_gb() >= DISCO_ALTO:
                n = s.get("intentos", 0) + 1
                try: A.lanzar("generar", s["id"]); marcar(s["id"], estado="en curso", intentos=n, inicio=round(time.time()))
                except Exception as e: marcar(s["id"], intentos=n, **(dict(estado="error", error=f"No se pudo empezar: {e}"[:200], fin=round(time.time())) if n >= 3 else {}))
    if time.time() - marca["latido"] > 60: marca["latido"] = time.time(); salud(ocupada=A.ocupado())


def iniciar(A):
    """Al encender: fija la carpeta del respaldo, anota el arranque y recupera el trabajo que siguiera vivo."""
    global RESP
    RESP = os.path.join(os.path.dirname(A.DRIVE), "Voz de Tito respaldo", "Código diario")
    s = leer(F("salud.json"), {}); medir(tipo="arranque", sin_servicio=max(0, round(time.time() - s["latido"]) - 75) if s.get("latido") else None)
    T = leer(F("trabajo.json"))
    if T and vivo(T.get("pid")): A.trabajo["p"] = Adoptado(T["pid"]); A.trabajo["id"] = T["id"]


# ---------- biblioteca: cada audio guardado lleva numero, fecha y tema ----------
def tema_de(g):
    """Serie y tema a partir del titulo. 'Serie - Tema' va a la carpeta de la serie; sin guion va a General. Sin titulo, el tema sale de la primera frase."""
    t = re.sub(r"\s+", " ", str(g.get("titulo") or "")).strip()
    if not t or t == "Sin nombre":
        l = next((l["texto"] for l in g.get("lineas", []) if l["emo"] not in GESTOS), "")
        t = " ".join(re.sub(r"[^\w ]", "", l).split()[:6]) or "Audio"
    serie, _, tema = t.partition(" - ") if " - " in t else ("General", "", t)
    limpia = lambda s: re.sub(r"[^\w .,-]", "", s).strip(" .-")[:70].strip() or "Audio"
    return limpia(serie)[:40].strip(), limpia(tema)


def siguiente(I):
    n = [x["numero"] for x in I.values()]
    for _, _, fs in os.walk(BIB): n += [int(m[1]) for f in fs if (m := re.match(r"(\d{3,5}) ", f))]
    return max(n, default=0) + 1


def registrar(i, origen="pantalla"):
    """Copia el audio terminado a la Biblioteca. Un proyecto conserva su numero; si se guarda otra vez queda como v2, v3. Nunca borra."""
    d = os.path.join(P, str(i)); g = leer(f"{d}/guion.json"); e = leer(f"{d}/estado.json", {})
    if not i or not g or not os.path.exists(f"{d}/final.mp3"): raise ValueError("Ese audio todavía no está terminado")
    with candado:
        I = leer(F("biblioteca.json"), {}); x = I.get(i); serie, tema = tema_de(g)
        num = x["numero"] if x else siguiente(I); fecha = x["fecha"] if x else time.strftime("%Y-%m-%d"); v = x["version"] + 1 if x else 1
        car = os.path.join(BIB, serie); os.makedirs(car, exist_ok=True); nom = lambda: f"{num:03d} {fecha} {tema}" + (f" v{v}" if v > 1 else "")
        while os.path.exists(os.path.join(car, nom() + ".mp3")): v += 1
        for ext in ("mp3", "wav"):
            if os.path.exists(f"{d}/final.{ext}"): shutil.copy2(f"{d}/final.{ext}", os.path.join(car, f"{nom()}.{ext}"))
        I[i] = dict(numero=num, fecha=fecha, serie=serie, tema=tema, version=v, archivo=os.path.join(serie, nom()), duracion=e.get("duracion"), voz=g.get("voz", "tito"), origen=origen, guardado=round(time.time()))
        guardar(F("biblioteca.json"), I)
    return dict(nombre=nom(), ruta=os.path.join(car, nom() + ".mp3"), numero=num)


def biblioteca():
    I = leer(F("biblioteca.json"), {})
    return sorted((dict(x, proyecto=i, hay=os.path.exists(os.path.join(BIB, x["archivo"] + ".mp3"))) for i, x in I.items()), key=lambda x: -x["numero"])


# ---------- salud, respaldo y medidores ----------
def respaldar():
    """Copia del codigo (sin audios, modelos ni grabaciones) a la carpeta de respaldo. Conserva las ultimas 14."""
    git = "/usr/bin/git"; tmp, h = F("_respaldo.tmp"), F("_historial.bundle")
    r = subprocess.run([git, "ls-files", "-co", "--exclude-standard", "-z"], cwd=B, capture_output=True, timeout=60)
    l = [f for f in r.stdout.decode("utf-8", "replace").split("\0") if f] if r.returncode == 0 else []
    if not l:   # la carpeta no esta bajo git: se copian los archivos de codigo que haya
        for c, ds, fs in os.walk(B):
            ds[:] = [d for d in ds if d not in (".venv", "modelos", "referencia", "salidas", "voces", "construir", "__pycache__", "nube", ".git")]
            l += [os.path.relpath(os.path.join(c, f), B) for f in fs if f.endswith((".py", ".html", ".css", ".js", ".json", ".md", ".sh", ".swift", ".plist", ".txt"))]
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in l:
            p = os.path.join(B, f)
            if f and os.path.isfile(p) and os.path.getsize(p) < 3_000_000: z.write(p, f)
        if subprocess.run([git, "bundle", "create", h, "--all"], cwd=B, capture_output=True, timeout=120).returncode == 0: z.write(h, "historial de cambios.bundle"); os.remove(h)
    os.makedirs(RESP, exist_ok=True); n = f"voz-tito código {time.strftime('%Y-%m-%d')}.zip"; shutil.copy(tmp, os.path.join(RESP, n)); os.remove(tmp)
    for f in sorted(f for f in os.listdir(RESP) if f.startswith("voz-tito código ") and f.endswith(".zip"))[:-14]: os.remove(os.path.join(RESP, f))
    return n


def respaldar_grabaciones(desde=0):
    """Copia las grabaciones y las voces a la carpeta de respaldo privada si hay algo mas nuevo que la ultima copia. Conserva las dos ultimas."""
    L = [os.path.join(r, f) for d in GRAB for r, _, fs in os.walk(d) for f in fs if not f.startswith(".")]; ult = max((os.path.getmtime(f) for f in L), default=0)
    if not L or ult <= desde: return None
    car = os.path.dirname(RESP); os.makedirs(car, exist_ok=True); n = f"Grabaciones {time.strftime('%Y-%m-%d')}.zip"; tmp = F("_grabaciones.tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for f in L: z.write(f, os.path.relpath(f, B))
        for f in ("emociones.json", "frases.json", "pronunciacion.json"):
            if os.path.exists(os.path.join(B, f)): z.write(os.path.join(B, f), f)
    shutil.move(tmp, os.path.join(car, n))
    for f in sorted(f for f in os.listdir(car) if f.startswith("Grabaciones ") and f.endswith(".zip"))[:-2]: os.remove(os.path.join(car, f))
    return n, ult


def salud(forzar=False, ocupada=False):
    """Latido cada minuto; cada hora revisa el disco y hace las copias que falten."""
    with candado:
        s = leer(F("salud.json"), {}); ahora = time.time(); s["latido"] = round(ahora)
        if forzar or ahora - s.get("revisado", 0) > 3600:
            hoy = time.strftime("%Y-%m-%d"); s.update(revisado=round(ahora), libre=round(libre_gb(), 1))
            if RESP and (forzar or s.get("respaldo") != hoy):
                try: s.update(respaldo_archivo=respaldar(), respaldo=hoy, respaldo_error=None)
                except Exception as e: s["respaldo_error"] = f"{type(e).__name__}: {e}"[:200]
            if RESP and not ocupada and s["libre"] >= DISCO_ALTO:
                try:
                    g = respaldar_grabaciones(s.get("grabaciones_hasta", 0))
                    if g: s.update(grabaciones=time.strftime("%Y-%m-%d"), grabaciones_archivo=g[0], grabaciones_hasta=g[1])
                    s["grabaciones_error"] = None
                except Exception as e: s["grabaciones_error"] = f"{type(e).__name__}: {e}"[:200]
            if s["libre"] < DISCO_AVISO and s.get("avisado") != hoy: s["avisado"] = hoy; avisar(f"Quedan {s['libre']:.0f} GB libres en la Mac. Conviene liberar espacio.")
        guardar(F("salud.json"), s); return s


def mediana(v):
    v = sorted(v); n = len(v)
    return None if not n else round(v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2, 1)


def medidores():
    L = []
    try:
        with open(F("medidores.jsonl"), encoding="utf-8") as f:
            for x in f:
                try: L.append(json.loads(x))
                except ValueError: pass
    except OSError: pass
    sem = time.time() - 7 * 86400; T = [x for x in L if x.get("tipo") == "trabajo"]; S = [x for x in T if x["hora"] > sem]
    A = [x for x in L if x.get("tipo") == "arranque" and x["hora"] > sem]; V = [x["velocidad"] for x in T if x.get("velocidad")][-20:]
    return dict(velocidad=mediana(V), muestras=len(V), trabajos=len(S), sin_terminar=sum(x.get("fase") != "listo" for x in S), minutos=round(sum(x.get("audio") or 0 for x in S) / 60, 1),
                arranques=len(A), sin_servicio=round(sum(x.get("sin_servicio") or 0 for x in A) / 3600, 1))


def datos(A):
    s = leer(F("salud.json"), {}); C = cola(); lib = s.get("libre"); av = []
    tit = lambda i: (leer(os.path.join(P, str(i), "guion.json")) or {}).get("titulo") or {"taller": "Creando una voz", "aprender": "Aprendiendo tus grabaciones"}.get(i, str(i))
    if lib is not None and lib < DISCO_ALTO: av.append(f"Quedan {lib:.0f} GB libres. La cola no empieza audios nuevos hasta que haya al menos {DISCO_ALTO} GB.")
    elif lib is not None and lib < DISCO_AVISO: av.append(f"Quedan {lib:.0f} GB libres en la Mac. Conviene liberar espacio antes de un video largo.")
    if s.get("respaldo_error"): av.append("No se pudo hacer la copia diaria del código: " + s["respaldo_error"])
    if s.get("grabaciones_error"): av.append("No se pudo copiar las grabaciones al respaldo: " + s["grabaciones_error"])
    for k, n in (("buzon", "el buzón de Drive"), ("nube", "el puente con tu servidor"), ("fabrica", "la cola")):
        if A.trabajo.get(k): av.append(f"Falla en {n}: {A.trabajo[k]}")
    act = A.trabajo["id"] if A.ocupado() else None; e = leer(os.path.join(P, str(act), "estado.json"), {}) if act else {}
    try:
        import lab; pend = sum(p["pendientes"] for p in lab.vista())
    except Exception: pend = None
    return dict(avisos=av, ahora=dict(id=act, titulo=tit(act), fase=e.get("fase"), hechas=e.get("hechas"), total=e.get("total")) if act else None,
                espera=[dict(id=x["id"], titulo=tit(x["id"]), intentos=x.get("intentos", 0)) for x in C if x["estado"] == "espera"],
                recientes=[dict(id=x["id"], titulo=tit(x["id"]), estado=x["estado"], error=x.get("error"), fin=x.get("fin")) for x in C if x["estado"] not in ("espera", "en curso")][-6:][::-1],
                biblioteca=biblioteca(), medidores=medidores(), libre=lib, respaldo=s.get("respaldo"), respaldo_archivo=s.get("respaldo_archivo"), grabaciones=s.get("grabaciones"), encendida=round(INICIO), votos_pendientes=pend,
                respaldo_local=bool(RESP and os.path.abspath(RESP).startswith(B + os.sep)))


# ---------- instrucciones listas para copiar en ChatGPT, Claude o Gemini ----------
DESCR = {"platicando": "el tono base, contando algo a un amigo", "explicando": "enseñar algo paso a paso", "motivando": "animar, con calor", "energia": "arranques y exclamaciones",
         "serio": "verdades, cifras, remates secos", "pregunta": "preguntas de verdad", "sorpresa": "el giro, lo inesperado", "chisme": "bajar la voz, contar un secreto",
         "burla": "ironía y sarcasmo", "riendo": "hablar con risa", "queja": "fastidio con humor", "enojo": "molestia de verdad", "cansado": "derrota, pesadez", "desahogo": "algo personal que pesa"}
EJEMPLO = """[platicando|0.3] Le debían dinero desde hace *dos* años.
[platicando|0.6] Y hoy, por fin, le escribieron.
[sorpresa|0.3] ¡Ya te deposité *todo*!
[serio|0.9] Abrió el banco.
[serio|0.8] *Cero*.
[pregunta|0.4] ¿Ya viste qué día es hoy?
[burla|0.3] El que no paga no tiene vergüenza. Pero calendario, *sí*."""
DONDE = "Pega el texto una sola vez en las instrucciones de un proyecto de ChatGPT o de Claude, o en las de un Gem de Gemini. Si tu IA no tiene eso, pégalo al inicio de un chat nuevo. Después solo le pides el audio."


def guionista(nombre, buzon, E, S):
    """Instrucciones para que una IA escriba guiones en el formato del programa, con las emociones grabadas en esta instalacion."""
    emos = "\n".join(f"{'energía' if k == 'energia' else k}: {DESCR.get(k, 'úsala cuando encaje con la frase')}." for k in E)
    ej = f"\nEJEMPLO\nGUION PARA VOZ\nTítulo: El que nunca paga\nVoz: mi voz\nRitmo: Ágil\nCalidad: Alta\n\n{EJEMPLO}\n" if {"platicando", "sorpresa", "serio", "pregunta", "burla"} <= set(E) else ""
    son = f"\nSONIDOS, SOLOS EN SU LÍNEA\n{' '.join(S)}\nMáximo dos por minuto. Son sonidos míos grabados.\n" if S else "\nNo uses risas ni sonidos entre corchetes: todavía no los he grabado.\n"
    return f"""Eres mi guionista y director de voz. Trabajas para mi programa "{nombre}", que genera audios con mi voz en mi Mac. Cuando te pida un audio, entrega un GUION DIRIGIDO con el formato exacto de abajo. El programa no entiende otro formato.

QUÉ HACER CUANDO PIDA UN AUDIO
1. Si te doy una idea, escribe el guion. Si te doy un texto terminado, no cambies mis palabras: solo divídelo y dirígelo.
2. No inventes datos, cifras ni anécdotas mías. Si falta algo importante, pregúntame una sola cosa.
3. Enséñame el guion en un bloque de texto y espera mi visto bueno.
4. Cuando lo apruebe: si en este chat tienes una herramienta para guardar archivos en mi Google Drive, guárdalo como archivo .txt (texto simple, no documento de Google) en la carpeta "{buzon}". Si no la tienes, dímelo y deja el guion en un bloque para que yo lo copie y lo pegue en el programa.
5. No digas que generaste el audio: tú haces el guion y mi Mac hace el audio.

FORMATO
GUION PARA VOZ
Título: nombre corto
Voz: mi voz
Ritmo: Ágil
Calidad: Alta

[emoción|pausa] Una frase con la palabra *importante* marcada.

- La primera línea siempre es GUION PARA VOZ.
- Título: si el audio es de una serie, usa la forma Serie - Tema, por ejemplo "Estoicismo - Cómo dominar la ira". Solo letras, números, espacios, puntos y guiones; máximo 60 letras.
- Voz: mi voz, salvo que yo pida otra. Ritmo: Normal, Ágil o Rápido. Calidad: Alta para publicar, Normal para pruebas.
- Una frase por línea. Cada línea empieza con su emoción y los segundos de pausa que van DESPUÉS de esa frase.
- Escribe solo lo que se dice en voz alta. Nada de acotaciones como (se ríe) o "pausa dramática".

EMOCIONES PERMITIDAS, NINGUNA OTRA
{emos}
{son}
CÓMO DIRIGIR PARA QUE SUENE HUMANO
1. Decide antes la intención de cada frase: plantear, tensar, girar o rematar.
2. Contraste. No uses la misma emoción más de tres líneas seguidas. La emoción se nota por el cambio.
3. Frases de 4 a 14 palabras. Mezcla cortas y largas. Una frase de una o dos palabras pega fuerte.
4. Pausas: 0.2 a 0.3 si la idea sigue; 0.4 a 0.5 entre ideas; 0.6 a 0.8 antes del giro; 0.8 a 1.2 antes del remate. No pongas la misma pausa en todas.
5. Marca con *asteriscos* una sola palabra por frase, la que cambia el sentido. Deja varias frases sin marca. El programa elige la toma donde esa palabra pesa más.
6. Pon esa palabra al final de la frase cuando se pueda.
7. La puntuación es actuación: ¡ ! sube la energía, ¿ ? abre la frase, los puntos suspensivos dejan duda y la coma da un respiro. No escribas palabras enteras en mayúsculas.
8. Escribe como se habla. Una muletilla cada tres o cuatro frases, no más.
9. Escribe las siglas y las palabras de otro idioma como suenan. Las cifras, los porcentajes y los montos sí los entiende: 5,000, 25%, $20.
10. Escribe en el español que yo uso contigo, natural y hablado. Evita regionalismos que no se entiendan fuera de mi país.
11. Un minuto de audio son unas 130 a 150 palabras, contando las pausas.
{ej}
ANTES DE ENTREGAR, REVISA
- Que la primera línea sea GUION PARA VOZ.
- Que todas las emociones estén en la lista.
- Que haya al menos tres emociones distintas y pausas diferentes.
- Que no haya más de una palabra marcada por frase.
- Que leído en voz alta suene a conversación, no a artículo."""


def instrucciones(A):
    """Textos para pegar en una IA. El guionista lleva las emociones y los sonidos que esta instalacion tiene grabados."""
    from comun import gestos
    nombre = os.path.basename(MUS); buzon = " / ".join(A.BUZON.replace(os.sep, "/").split("/")[-2:]); E = list(leer(os.path.join(B, "emociones.json"), {}) or {})
    S = [t for k, t in (("risita", "[risita]"), ("carcajada", "[carcajada]"), ("suspiro", "[suspiro]"), ("ironia", "[ja]")) if gestos(k)]; L = []; propio = os.path.join(B, "instrucciones_guionista.txt")
    if os.path.exists(propio):
        L.append(dict(id="guionista_propio", titulo="Guionista y director de voz, tu versión", nota="Tu texto afinado, guardado en instrucciones_guionista.txt dentro del programa.", texto=open(propio, encoding="utf-8").read().strip()))
    L.append(dict(id="guionista", titulo="Guionista y director de voz" + (", versión general" if L else ""),
                  nota=f"Para que la IA te escriba guiones en el formato del programa. Lleva tus {len(E)} emociones grabadas." if E else "Primero graba tu voz en Grabar mi voz: este texto lleva la lista de tus emociones y todavía no hay ninguna.",
                  texto=guionista(nombre, buzon, E, S) if E else None))
    L.append(dict(id="mantenimiento", titulo="Mantenimiento del programa", nota="Para una IA con acceso a la Terminal de esta Mac que vaya a corregir o mejorar el programa.", texto=f"""Vas a trabajar en mi programa "{nombre}", un clon de voz local instalado en esta Mac, en la carpeta {B}. Tienes acceso a la Terminal de esta Mac.

Antes de tocar nada:
1. Lee completos PARA_IA.md y MANUAL.md, que están en esa carpeta.
2. Mira el estado real: curl -s http://127.0.0.1:8798/fab/datos y git -C "{B}" log --oneline | head -5

Reglas:
- Antes de cambiar algo que funciona, cópialo en registros/copia_<fecha>_<tema>/.
- Aplica cada cambio con un script que exija que el texto original aparezca una sola vez.
- Después corre las pruebas internas: .venv/bin/python guion.py, .venv/bin/python lab.py y .venv/bin/python fabrica.py
- Reinicia solo con: launchctl kickstart -k gui/$(id -u)/com.tito.vozdetito.servidor. No uses nohup ni detengas procesos que no iniciaste.
- No generes voz junto con otro trabajo pesado: la Mac puede quedarse sin memoria.
- Mis grabaciones son privadas: no las subas ni las copies fuera de esta Mac.
- No reveles el orden de una prueba a ciegas que yo no haya votado.
- No crees cuentas, no aceptes términos y no gastes dinero por mí.
- Al terminar, guarda el cambio en git y dime qué cambiaste, qué comprobaste y qué no.

Cuando hayas leído todo, dime en tres líneas qué entendiste y pregúntame qué quiero cambiar."""))
    return dict(donde=DONDE, lista=L)


# ---------- pantalla ----------
PAGINA = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Manual · Voz de Tito</title>
<link rel="stylesheet" href="/lab/tema.css"><style>body{margin:0;background:#0d0f13;color:#f4f2ed;font:16px/1.6 -apple-system,system-ui,sans-serif}main{max-width:820px;margin:0 auto;padding:28px 28px 80px}
table{border-collapse:collapse;width:100%;margin:12px 0}th,td{border:1px solid #272c35;padding:8px 10px;text-align:left;vertical-align:top}th{color:#98a1ac;font-weight:600}
pre{background:#16191f;border:1px solid #272c35;border-radius:10px;padding:12px 14px;overflow:auto;font-size:14px}code{background:#16191f;padding:1px 5px;border-radius:5px}
.nav{flex-wrap:wrap}h1{font-size:26px;margin:18px 0}h2{font-size:19px;text-transform:none;letter-spacing:0;color:#f4f2ed;margin:36px 0 8px}h3{font-size:16px;margin:22px 0 6px}li{margin:3px 0}</style></head>
<body><main><nav class="fila nav" aria-label="Secciones"><button id="n1">Crear audio</button><button id="n2">Voces</button><button id="n3">Guiones recibidos</button><button id="grabar">Grabar mi voz</button><button id="nlab">Laboratorio</button><button id="nfab" aria-current="true">Fábrica</button></nav>
<p><a href="/fab">Volver a la Fábrica</a></p>{cuerpo}</main>
<script>for(const [i,u] of [["n1","/"],["n2","/#voces"],["n3","/#guiones"],["grabar","/grabar"],["nlab","/lab"],["nfab","/fab"]])document.getElementById(i).onclick=()=>location.href=u</script></body></html>"""


def md(t):
    """Markdown sencillo a HTML, para mostrar el manual dentro del programa."""
    en = lambda s: re.sub(r"(https?://[^\s<]+)", r'<a href="\1">\1</a>', re.sub(r"`([^`]+)`", r"<code>\1</code>", re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s, quote=False))))
    o, L, i = [], t.split("\n"), 0
    while i < len(L):
        l = L[i]
        if l.startswith("    ") and l.strip():
            b = []
            while i < len(L) and (L[i].startswith("    ") or not L[i].strip()): b.append(L[i][4:]); i += 1
            o.append("<pre>" + html.escape("\n".join(b).rstrip(), quote=False) + "</pre>"); continue
        if l.startswith("|"):
            f = []
            while i < len(L) and L[i].startswith("|"): f.append([c.strip() for c in L[i].strip().strip("|").split("|")]); i += 1
            f = [r for r in f if not all(re.fullmatch(r":?-+:?", c) for c in r)]
            o.append("<table>" + "".join("<tr>" + "".join(("<th>%s</th>" if n == 0 else "<td>%s</td>") % en(c) for c in r) + "</tr>" for n, r in enumerate(f)) + "</table>"); continue
        if m := re.match(r"(\d+\.|-) ", l):
            q, b = ("ul" if m[1] == "-" else "ol"), []
            while i < len(L) and re.match(r"(\d+\.|-) ", L[i]): b.append("<li>" + en(re.sub(r"^(\d+\.|-) ", "", L[i])) + "</li>"); i += 1
            o.append(f"<{q}>" + "".join(b) + f"</{q}>"); continue
        if m := re.match(r"(#{1,3}) (.+)", l): o.append(f"<h{len(m[1])}>{en(m[2])}</h{len(m[1])}>")
        elif l.strip() and not l.startswith("!["): o.append("<p>" + en(l) + "</p>")
        i += 1
    return "\n".join(o)


def sirve(h, f):
    with open(f, "rb") as a: b = a.read()
    tipo = "audio/mpeg" if f.endswith(".mp3") else "audio/wav"
    if q := re.fullmatch(r"bytes=(\d+)-(\d*)", h.headers.get("Range", "")):
        a, z = int(q[1]), min(int(q[2] or len(b) - 1), len(b) - 1)
        if a <= z: return h.r(b[a:z + 1], 206, tipo, [("Content-Range", f"bytes {a}-{z}/{len(b)}"), ("Accept-Ranges", "bytes")])
    return h.r(b, tipo=tipo, extra=[("Accept-Ranges", "bytes")])


def get(h, u, A):
    if u in ("/fab", "/fab/"):
        with open(os.path.join(B, "fabrica.html"), "rb") as f: return h.r(f.read(), tipo="text/html; charset=utf-8")
    if u == "/fab/datos": return h.r(datos(A))
    if u == "/fab/instrucciones": return h.r(instrucciones(A))
    if u == "/fab/manual":
        try: t = open(os.path.join(B, "MANUAL.md"), encoding="utf-8").read()
        except OSError: t = "# Manual\n\nFalta el archivo MANUAL.md en la carpeta del programa."
        return h.r(PAGINA.replace("{cuerpo}", md(t)).encode(), tipo="text/html; charset=utf-8")
    if m := re.fullmatch(r"/fab/audio/(\d{1,5})", u):
        x = next((x for x in biblioteca() if x["numero"] == int(m[1]) and x["hay"]), None)
        return sirve(h, os.path.join(BIB, x["archivo"] + ".mp3")) if x else h.r({}, 404)
    h.r({}, 404)


def accion(a, c, A):
    if a == "quitar":
        i = str(c.get("id") or "")
        if not sacar(i): raise ValueError("Ese audio ya no está esperando")
        e = leer(os.path.join(P, i, "estado.json"), {})
        if e.get("fase") == "en cola": guardar(os.path.join(P, i, "estado.json"), {**e, "fase": "detenido"})
        return {"ok": True}
    if a == "mostrar":
        x = next((x for x in biblioteca() if x["numero"] == int(c["numero"]) and x["hay"]), None)
        if not x: raise ValueError("Ese archivo ya no está en la carpeta")
        subprocess.run(["/usr/bin/open", "-R", os.path.join(BIB, x["archivo"] + ".mp3")]); return {"ok": True}
    if a == "carpeta":
        os.makedirs(BIB, exist_ok=True); subprocess.run(["/usr/bin/open", BIB]); return {"ok": True}
    if a == "respaldar":
        s = salud(forzar=True)
        if s.get("respaldo_error"): raise ValueError("No se pudo: " + s["respaldo_error"])
        return {"archivo": s.get("respaldo_archivo")}
    raise ValueError("Acción desconocida")


if __name__ == "__main__":   # prueba interna: carpeta temporal, procesos de mentira; no toca los datos ni genera voz
    import signal, sys, tempfile
    T = tempfile.mkdtemp(prefix="fab"); R = os.path.join(T, "registros"); P = os.path.join(T, "proyectos"); BIB = os.path.join(T, "Biblioteca"); os.makedirs(R); os.makedirs(P)
    dichos = []; avisar = dichos.append; hoy = time.strftime("%Y-%m-%d"); GRAB = [os.path.join(T, "grabaciones")]; os.makedirs(GRAB[0]); open(GRAB[0] + "/a1.wav", "wb").write(b"RIFF0000")

    class A:
        trabajo = {"p": None, "id": None}; cerrojo = threading.Lock(); lanzados = []; DRIVE = os.path.join(T, "Mi unidad", "Clon")
        @staticmethod
        def ocupado(): return A.trabajo["p"] is not None and A.trabajo["p"].poll() is None
        @staticmethod
        def lanzar(accion, i):
            A.trabajo["p"] = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "obrero.py"], start_new_session=True); A.trabajo["id"] = i
            A.lanzados.append(i); anotar_inicio(accion, i, A.trabajo["p"].pid)

    def proyecto(i, titulo, n=2):
        d = os.path.join(P, i); os.makedirs(d + "/tomas")
        guardar(d + "/guion.json", dict(titulo=titulo, voz="tito", tomas=3, lineas=[dict(emo="serio", texto=f"¡Hoy te cuento *{k}* cosas que nadie dice del dinero!", pausa=.3, toma=0) for k in range(n)] + [dict(emo="risita", texto="Risita", pausa=.2, toma=0)]))
        guardar(d + "/estado.json", {"fase": "en cola"})

    def finales(i):
        for x in ("mp3", "wav"): open(os.path.join(P, i, "final." + x), "wb").write(b"0" * 2000)

    def acaba(i, fase=None, tomas=6):
        d = os.path.join(P, i)
        if fase:
            for k in range(tomas): open(f"{d}/tomas/t{k}.wav", "wb").write(b"RIFF")
            finales(i); guardar(d + "/estado.json", {"fase": fase, "duracion": 20.0, "hora": time.time(), **({"error": "falló la prueba"} if fase == "error" else {})})
        A.trabajo["p"].kill(); A.trabajo["p"].wait()

    est = lambda i: [x["estado"] for x in cola() if x["id"] == i][-1]
    a, b, c = "20260101-000001", "20260101-000002", "20260101-000003"
    proyecto(a, "Estoicismo - Cómo dominar la ira"); proyecto(b, "El loro políglota"); proyecto(c, "Sin nombre")
    assert tema_de(leer(f"{P}/{a}/guion.json")) == ("Estoicismo", "Cómo dominar la ira") and tema_de(leer(f"{P}/{b}/guion.json")) == ("General", "El loro políglota")
    assert tema_de(leer(f"{P}/{c}/guion.json")) == ("General", "Hoy te cuento 0 cosas que"), tema_de(leer(f"{P}/{c}/guion.json"))
    # cola: espera su turno, empieza sola, reintenta si se corta, respeta Detener y anota errores
    A.lanzar("generar", a); assert encolar(b) == 1 and encolar(c) == 2 and encolar(b) == 1 and len(cola()) == 2
    vuelta(A); assert A.lanzados == [a] and en_cola(c) == 2
    acaba(a, "listo"); vuelta(A); assert A.lanzados == [a, b] and est(b) == "en curso" and en_cola(c) == 1 and A.ocupado()
    m = [json.loads(x) for x in open(F("medidores.jsonl"))]; assert m[-1]["id"] == a and m[-1]["completo"] and m[-1]["fase"] == "listo" and m[-1]["frases"] == 2, m
    acaba(b); vuelta(A); assert A.lanzados == [a, b, b] and [x["intentos"] for x in cola() if x["id"] == b] == [2], cola()
    marcar(b, detenido=True); acaba(b); vuelta(A); assert est(b) == "detenido" and A.lanzados[-1] == c
    acaba(c, "error"); vuelta(A); assert est(c) == "error" and not A.ocupado() and len(A.lanzados) == 4 and not os.path.exists(F("trabajo.json"))
    encolar(a); assert accion("quitar", {"id": a}, A) == {"ok": True} and en_cola(a) is None
    try: accion("quitar", {"id": a}, A); raise SystemExit("debio rechazar")
    except ValueError: pass
    # reinicio de la aplicacion con un trabajo vivo: se adopta y se puede detener
    guardar(f"{P}/{a}/estado.json", {"fase": "en cola"}); A.lanzar("generar", a); pp = A.trabajo["p"]; A.trabajo.update(p=None, id=None); assert not A.ocupado()
    iniciar(A); assert A.ocupado() and A.trabajo["id"] == a and isinstance(A.trabajo["p"], Adoptado)
    os.killpg(A.trabajo["p"].pid, signal.SIGTERM); pp.wait(); A.trabajo["p"].wait(10); assert not A.ocupado()
    vuelta(A); assert not os.path.exists(F("trabajo.json")) and any(x.get("tipo") == "arranque" for x in map(json.loads, open(F("medidores.jsonl"))))
    # biblioteca: numero, fecha y tema; conserva el numero al guardar otra vez; no repite numeros aunque se pierda el indice
    r = registrar(a); assert r["numero"] == 1 and r["nombre"] == f"001 {hoy} Cómo dominar la ira" and os.path.exists(r["ruta"]) and "/Estoicismo/" in r["ruta"] and os.path.exists(r["ruta"][:-3] + "wav"), r
    r2 = registrar(a); assert r2["numero"] == 1 and r2["nombre"].endswith(" v2") and os.path.exists(r["ruta"]) and os.path.exists(r2["ruta"])
    try: registrar(b); raise SystemExit("debio rechazar")
    except ValueError: pass
    finales(b); assert registrar(b, "buzón")["nombre"] == f"002 {hoy} El loro políglota"
    os.remove(F("biblioteca.json")); r3 = registrar(c); assert r3["numero"] == 3 and "/General/" in r3["ruta"], r3
    assert [x["numero"] for x in biblioteca()] == [3] and biblioteca()[0]["hay"]
    # manual, salud, respaldo y medidores
    h = md("# T\n\nHola **mundo** https://x.y/z\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n1. uno\n2. dos\n\n    codigo <x>\n\n- p\n")
    assert all(x in h for x in ("<h1>T</h1>", "<b>mundo</b>", '<a href="https://x.y/z">', "<table><tr><th>a</th>", "<td>2</td>", "<ol><li>uno</li><li>dos</li></ol>", "codigo &lt;x&gt;", "<ul><li>p</li></ul>")), h
    s = salud(forzar=True); assert s["libre"] > 0 and not s.get("respaldo_error") and s["respaldo"] == hoy, s
    z = zipfile.ZipFile(os.path.join(RESP, s["respaldo_archivo"])).namelist()
    assert "app.py" in z and "fabrica.py" in z and "historial de cambios.bundle" in z and not [f for f in z if f.lower().endswith((".wav", ".mp3", ".safetensors", ".npz"))], z[:20]
    assert s.get("grabaciones") == hoy and zipfile.ZipFile(os.path.join(os.path.dirname(RESP), s["grabaciones_archivo"])).namelist()[0].endswith("a1.wav") and respaldar_grabaciones(s["grabaciones_hasta"]) is None, s
    M = medidores(); assert M["trabajos"] == 5 and M["sin_terminar"] == 4 and M["arranques"] == 1, M
    A.BUZON = os.path.join(A.DRIVE, "Guiones por generar"); J = instrucciones(A); assert [x["id"] for x in J["lista"]][-2:] == ["guionista", "mantenimiento"] and "PARA_IA.md" in J["lista"][-1]["texto"] and J["donde"]
    g = guionista("Voz de Prueba", "Clon / Guiones por generar", ["platicando", "serio", "energia", "rara"], ["[risita]"]); assert all(x in g for x in ("GUION PARA VOZ", "energía: arranques", "rara: úsala", "[risita]", "Voz de Prueba", "Clon / Guiones por generar")) and "EJEMPLO" not in g and "{" not in g, g[:300]
    assert "EJEMPLO" in guionista("V", "c", list(DESCR), []) and "todavía no los he grabado" in guionista("V", "c", list(DESCR), [])
    D = datos(A); assert D["ahora"] is None and D["espera"] == [] and len(D["recientes"]) == 2 and isinstance(D["avisos"], list) and D["libre"] > 0
    shutil.rmtree(T); print("fabrica.py: pruebas correctas en", T, "| archivos en el respaldo:", len(z), "| avisos:", dichos)
