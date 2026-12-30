"""Reglas compartidas entre la ventana (app.py) y el obrero."""
import glob, hashlib, json, os, re
B = os.path.dirname(os.path.abspath(__file__)); GD = os.path.join(B, "referencia", "gestos"); VOCES = os.path.join(B, "voces")
NOMBRES = {"energia": "Energía", "queja": "Queja", "serio": "Serio", "pregunta": "Pregunta", "riendo": "Riéndome", "burla": "Burla", "sorpresa": "Sorpresa",
           "enojo": "Enojo", "chisme": "Chisme", "cansado": "Cansado"}
GESTOS = {"risita": "Risita", "carcajada": "Carcajada", "suspiro": "Suspiro", "ironia": "Ja, irónico"}


def leer(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def guardar(p, x):
    json.dump(x, open(p + ".t", "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(p + ".t", p)


def gestos(n):
    return sorted(glob.glob(os.path.join(GD, n + "_*.wav")))


def diccionario():
    return leer(os.path.join(B, "pronunciacion.json"), {})


FEM = re.compile(r"(?!d[ií]as|(?:proble|te|siste|progra|pla|dra|idio|cli)mas|mapas|planetas)\w+as$", re.I)


def numeros(t):
    """Cifras escritas como se dicen: L 5,000 -> cinco mil lempiras; 25% -> veinticinco por ciento."""
    if not re.search(r"\d", t):
        return t
    try:
        from num2words import num2words
    except ImportError:
        return t
    N = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"

    def dice(n):
        n = n.replace(",", ""); a, _, b = n.partition(".")
        r = num2words(int(a), lang="es")
        return r if not b.strip("0") else r + " punto " + (num2words(int(b), lang="es") if b[0] != "0" and len(b) < 3 else " ".join(num2words(int(c), lang="es") for c in b))

    def corto(r):
        return re.sub(r"veintiuno$", "veintiún", re.sub(r"(?<!veinti)uno$", "un", r))

    def dinero(m):
        s, n = m[1], m[2]; a, _, b = n.replace(",", "").partition("."); una = int(a) == 1
        mon, cen = (("lempira", "lempiras") if s[0] in "Ll" else ("dólar", "dólares")), int((b + "00")[:2]) if b else 0
        if m[3]:
            return dice(n) + " " + m[3] + (" de " if m[3].startswith("mill") else " ") + mon[1]
        r = corto(num2words(int(a), lang="es")); de = " de" if int(a) >= 10 ** 6 and int(a) % 10 ** 6 == 0 else ""
        return f"{r}{de} {mon[0] if una else mon[1]}" + (f" con {corto(num2words(cen, lang='es'))} {'centavo' if cen == 1 else 'centavos'}" if cen else "")

    t = re.sub(rf"(?<!\w)(L\.?|Lps?\.?|US\$|\$)\s?({N})(?:\s(mil|millones|millón))?(?![\d\w])", dinero, t)
    t = re.sub(rf"(?<![\w.,-])({N})\s?%", lambda m: dice(m[1]) + " por ciento", t)
    t = re.sub(r"(?<![\w:])(\d{1,2}):(\d{2})(?![\w:])", lambda m: num2words(int(m[1]), lang="es").replace("uno", "una") + (" y " + num2words(int(m[2]), lang="es") if int(m[2]) else " en punto"), t)

    def suelto(m):
        r, sig = dice(m[1]), m[2] or ""
        if sig:
            p = sig.strip(); f = bool(FEM.match(p))
            r = re.sub(r"cientos\b", "cientas", r).replace("quinientos", "quinientas") if f else r
            if m[1] == "1": r = "una" if p.lower().endswith("a") and p.lower() not in ("día", "problema", "tema", "a", "sistema", "programa") else "un"
            elif r.endswith("uno") and p.lower() not in ("y", "o", "de", "a", "en", "por", "que", "con"): r = r[:-3] + "una" if f else corto(r)
        return r + sig
    return re.sub(rf"(?<![\w.,:/-])({N})(?![\d\w:/-])(\s+[^\W\d]+)?", suelto, t)


def hablar(t):
    """Texto como se le entrega al motor: signos limpios y palabras dificiles como suenan."""
    t = re.sub(r"\.{4,}|…", "...", re.sub(r"\s+", " ", t.replace("*", ""))).strip(); t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = numeros(t)
    for a, b in sorted(diccionario().items(), key=lambda x: -len(x[0])):
        t = re.sub(rf"(?<!\w){re.escape(a)}(?!\w)", lambda m: b, t, flags=re.I)
    if t and t[0].isalpha(): t = t[0].upper() + t[1:]
    return t if re.search(r"[.!?,;:]$", t) else t + "."


BASE_ORIGINAL = "Qwen3-TTS-12Hz-1.7B-Base-8bit"  # modelo con el que se hicieron las tomas antiguas


def base(l):
    v = l.get("voz") or "tito"
    return f"{l['emo']}|{hablar(l['texto'])}" + ("" if v == "tito" else f"|{v}")


def clave(l):
    """Nombre de una toma nueva: cambia con el texto, la emocion, la referencia grabada o el modelo."""
    from voz import RUTAS
    v = l.get("voz") or "tito"
    w = os.path.join(B, "referencia", "emociones", l["emo"] + ".wav") if v == "tito" else os.path.join(VOCES, v, "ref.wav")
    try:
        ref = hashlib.sha1(open(w, "rb").read()).hexdigest()
    except OSError:
        ref = ""
    texto = ((leer(os.path.join(B, "emociones.json"), {}).get(l["emo"]) if v == "tito" else leer(os.path.join(VOCES, v, "voz.json"))) or {}).get("texto", "")
    return hashlib.sha1(f"{base(l)}|{RUTAS['qwen']}|{ref}|{texto}".encode()).hexdigest()[:12]


def usada(l, d):
    """Clave de las tomas ya guardadas en el proyecto: sirve para abrirlo y mezclarlo tal como quedo."""
    k = leer(f"{d}/claves.json", {}).get(base(l))
    if k:
        return k
    vieja = hashlib.sha1(base(l).encode()).hexdigest()[:12]
    return vieja if os.path.exists(f"{d}/tomas/{vieja}_0.wav") else clave(l)


def voces():
    """Voces guardadas por Tito, aparte de la suya."""
    L = []
    for v in sorted(os.listdir(VOCES)) if os.path.isdir(VOCES) else []:
        j = leer(os.path.join(VOCES, v, "voz.json"))
        if not v.startswith("_") and j and os.path.exists(os.path.join(VOCES, v, "ref.wav")): L.append(dict(j, id=v))
    return L
