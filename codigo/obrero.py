"""Hace el trabajo pesado de la aplicacion. Uso: obrero.py generar|mezclar <carpeta del proyecto>

guion.json: {"lineas": [{"emo","pausa","texto","toma"(opcional)}], "tomas": 3, "realce": 1.0, "subir": 0}
Cada linea se identifica por su emocion y texto: si cambias una, solo se rehace esa.
"""
import difflib, gc, glob, json, os, random, re, sys, time
import numpy as np, soundfile as sf
import voz, actuar
from comun import B, GD, GESTOS, VOCES, base, clave, gestos, guardar, hablar, leer, usada
sys.path.insert(0, os.path.join(voz.B, "registros"))
SR = 24000


def estado(d, **k):
    guardar(f"{d}/estado.json", {**(leer(f"{d}/estado.json", {})), **k, "hora": time.time()})


def generar(d):
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    g, refs = leer(f"{d}/guion.json"), actuar.referencias(); os.makedirs(f"{d}/tomas", exist_ok=True); v = g.get("voz", "tito")
    if v != "tito":
        j = leer(f"{VOCES}/{v}/voz.json")
        if not j: raise ValueError("Esa voz ya no existe; elige otra")
        refs = {k: dict(wav=f"{VOCES}/{v}/ref.wav", texto=j["texto"]) for k in refs}
    voces = [l for l in g["lineas"] if l["emo"] not in GESTOS]
    C = leer(f"{d}/claves.json", {})
    for l in voces:
        if usada(l, d) != clave(l):
            l["toma"] = None  # cambio la referencia o el modelo: elegir de nuevo
        C[base(l)] = clave(l)
    guardar(f"{d}/claves.json", C); guardar(f"{d}/guion.json", g)
    pend = [(l, k) for l in voces for k in range(g["tomas"]) if not os.path.exists(f"{d}/tomas/{clave(l)}_{k}.wav")]
    if pend:
        estado(d, fase="cargando", hechas=0, total=len(pend)); mx.set_cache_limit(256 << 20)
        mod = load_model(os.path.join(voz.M, voz.RUTAS["qwen"]))
        for n, (l, k) in enumerate(pend):
            estado(d, fase="generando", hechas=n, total=len(pend))
            r, dicho = refs[l["emo"]], hablar(l["texto"]); esp, c = max(1.0, len(dicho) / 15), clave(l)
            for intento in range(3):
                mx.random.seed(int(c[:6], 16) + k + 100 * intento)
                x = voz.recorta(np.concatenate([np.array(a.audio, dtype=np.float32).reshape(-1) for a in mod.generate(
                    text=dicho, ref_audio=r["wav"], ref_text=r["texto"], lang_code="spanish", temperature=.9,
                    verbose=False, max_tokens=int(max(80, esp * 60)))]), SR)
                if .45 < len(x) / SR / esp < 2.3:
                    break
            sf.write(f"{d}/tomas/_t.wav", x, SR); os.replace(f"{d}/tomas/_t.wav", f"{d}/tomas/{c}_{k}.wav"); mx.clear_cache()
        del mod; gc.collect(); mx.clear_cache()
    import expresion
    ev = leer(f"{d}/evaluacion.json", {}); estado(d, fase="revisando")
    for l in voces:
        for k in range(g["tomas"]):
            n = f"{clave(l)}_{k}"
            if n not in ev:
                f = f"{d}/tomas/{n}.wav"; dice, pal = voz.transcribir(f)
                try:
                    v = expresion.medir(f)["std"]
                except Exception:
                    v = 0.0
                ig = max(difflib.SequenceMatcher(None, "".join(voz.norm(q)), "".join(voz.norm(b)), autojunk=False).ratio() for q in (l["texto"], hablar(l["texto"])) for b in (dice, hablar(dice)))
                ev[n] = dict(dice=dice, igual=round(ig, 3),
                             var=round(v, 2), seg=round(sf.info(f).duration, 2))
                try: ev[n]["picos"] = picos(f, pal)
                except Exception: ev[n]["picos"] = []
                guardar(f"{d}/evaluacion.json", ev)
            elif marcadas(l["texto"]) and "picos" not in ev[n]:
                f = f"{d}/tomas/{n}.wav"
                try: ev[n]["picos"] = picos(f, voz.transcribir(f)[1])
                except Exception: ev[n]["picos"] = []
                guardar(f"{d}/evaluacion.json", ev)
    for l in g["lineas"]:
        if l["emo"] not in GESTOS and l.get("toma") is None:
            l["toma"] = max(range(g["tomas"]), key=lambda k: (round(ev[f"{clave(l)}_{k}"]["igual"], 2), fuerza(l["texto"], ev[f"{clave(l)}_{k}"].get("picos")), min(ev[f"{clave(l)}_{k}"]["var"], 6.5)))
    guardar(f"{d}/guion.json", g); mezclar(d)


def marcadas(t):
    """Palabras entre asteriscos: las que deben pesar."""
    return {w for m in re.findall(r"\*([^*]+)\*", t) for w in voz.norm(m)}


def picos(f, pal):
    """Por palabra: cuanto sube el tono (semitonos) y la fuerza (dB) sobre lo normal de esa toma."""
    import parselmouth
    x, sr = sf.read(f, dtype="float64"); p = parselmouth.Sound(x, sr).to_pitch(.01, 65, 350); t, f0 = p.xs(), p.selected_array["frequency"]
    h = int(sr * .02); e = 20 * np.log10(np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(1)) + 1e-9); em = np.median(e[e > e.max() - 35]); med = np.median(f0[f0 > 0]); R = []
    for w in pal:
        s, q = f0[(t >= w["start"]) & (t <= w["end"]) & (f0 > 0)], e[int(w["start"] / .02):int(w["end"] / .02) + 1]
        R.append(["".join(voz.norm(w["text"])), round(float(12 * np.log2(np.percentile(s, 90) / med)), 1) if len(s) > 3 else 0.0, round(float(q.max() - em), 1) if len(q) else 0.0])
    return R


def fuerza(t, P):
    """Peso de las palabras marcadas; 0 si no hay marcas. Descarta saltos de tono imposibles."""
    m = marcadas(t); v = [min(max(st, -3), 9) + .5 * min(max(db, -6), 12) for w, st, db in P or [] if w in m]
    return round(sum(v) / len(v), 1) if v else 0.0


def reparte(g):
    """Elige una risa distinta cada vez; solo repite cuando ya uso todas."""
    for l in g["lineas"]:
        n = len(gestos(l["emo"])) if l["emo"] in GESTOS else 0
        if n and (l.get("toma") is None or l["toma"] >= n):
            usadas = [m["toma"] for m in g["lineas"] if m["emo"] == l["emo"] and m.get("toma") is not None]
            l["toma"] = min(range(n), key=lambda k: (usadas.count(k), random.random()))


def nivel(x):
    """Volumen de la parte que suena, sin contar los huecos entre golpes de risa."""
    h = SR // 50; e = np.sqrt((x[:max(1, len(x) // h) * h].reshape(-1, h) ** 2).mean(1)) if len(x) >= h else np.array([1e-4])
    return float(np.sqrt((e[e > e.max() * .15] ** 2).mean()))


def mezclar(d):
    g, partes = leer(f"{d}/guion.json"), []; reparte(g); guardar(f"{d}/guion.json", g)
    for l in g["lineas"]:
        gesto = l["emo"] in GESTOS
        if gesto and (not gestos(l["emo"]) or g.get("voz", "tito") != "tito"):  # las risas grabadas son de Tito
            continue
        x, _ = sf.read(gestos(l["emo"])[l["toma"]] if gesto else f"{d}/tomas/{usada(l, d)}_{l['toma']}.wav", dtype="float32")
        x = x * ((.075 / max(1e-4, nivel(x))) if gesto else (.08 / max(1e-4, np.sqrt((x ** 2).mean()))))
        if not gesto and (g["realce"] != 1 or g["subir"]):
            x = actuar.realzar(x, SR, g["realce"], g["subir"])
        partes += [x, np.zeros(int(l["pausa"] * SR), np.float32)]
    sf.write(f"{d}/_c.wav", np.concatenate(partes[:-1]), SR)
    voz.ff("-i", f"{d}/_c.wav", "-af", f"atempo={g.get('ritmo', 1)},loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", f"{d}/final.wav"); os.remove(f"{d}/_c.wav")
    voz.ff("-i", f"{d}/final.wav", "-b:a", "192k", f"{d}/final.mp3")
    estado(d, fase="listo", duracion=round(sf.info(f"{d}/final.wav").duration, 1), version=int(time.time()), error=None)


def tiempos(d):
    t, p = voz.transcribir(f"{d}/final.wav"); guardar(f"{d}/tiempos.json", {"text": t, "words": p})


def aprender(d):
    """Convierte las grabaciones nuevas en risas y emociones que la aplicacion puede usar."""
    import expresion
    os.makedirs(GD, exist_ok=True); F = {f["id"]: f for f in leer(f"{B}/frases.json")}; E = leer(f"{B}/emociones.json"); hecho = leer(f"{d}/aprendido.json", {})
    for i, f in F.items():
        w = f"{B}/referencia/{i}.wav"
        if f.get("tipo") not in ("gesto", "emocion") or not os.path.exists(w) or hecho.get(i) == os.path.getmtime(w):
            continue
        estado(d, fase="aprendiendo", que=f["titulo"]); tmp = f"{B}/referencia/_t.wav"; n = f["para"]
        voz.ff("-i", w, "-af", "highpass=f=70,afftdn=nr=14:nf=-52" if f["tipo"] == "gesto" else "highpass=f=70", "-ac", "1", "-ar", str(SR), tmp); x, _ = sf.read(tmp, dtype="float32")
        if f["tipo"] == "gesto":
            h = SR // 50; m = len(x) // h; e = np.sqrt((x[:m * h].reshape(m, h) ** 2).mean(1)); u = max(float(np.percentile(e, 98)) * .1, float(np.percentile(e, 10)) * 3, .003)
            on, seg = np.flatnonzero(e > u), []
            for q in on:
                if seg and q - seg[-1][1] <= 25: seg[-1][1] = q
                else: seg.append([q, q])
            seg = [(a, b) for a, b in seg if 12 <= b - a <= (350 if n in ("carcajada", "suspiro") else 175)][:15]
            if seg:
                for v in gestos(n): os.remove(v)
            for k, (a, b) in enumerate(seg):
                y = x[max(0, a * h - SR // 25):(b + 1) * h + SR // 12].copy(); r = min(len(y) // 4, SR // 50); y[:r] *= np.linspace(0, 1, r); y[-r:] *= np.linspace(1, 0, r)
                sf.write(f"{GD}/{n}_{k:02d}.wav", y, SR)
            f_ok = len(seg)
        else:
            _, P = voz.transcribir(tmp); fin = [k for k, p in enumerate(P) if re.search(r"[.!?]$", p["text"])] or [len(P) - 1]; ini = [0] + [k + 1 for k in fin if k + 1 < len(P)]; mejor = None
            for a in ini:
                for b in fin:
                    if b > a and 4 <= P[b]["end"] - P[a]["start"] <= 12:
                        s0, s1 = max(0, P[a]["start"] - .08), P[b]["end"] + .2; v = f"{B}/referencia/_v.wav"; sf.write(v, x[int(s0 * SR):int(s1 * SR)], SR); q = expresion.medir(v)["std"]
                        if not mejor or q > mejor[0]: mejor = (q, s0, s1, " ".join(p["text"] for p in P[a:b + 1]))
            f_ok = bool(mejor)
            if mejor:
                E[n] = dict(id=i, ini=round(mejor[1], 2), fin=round(mejor[2], 2), texto=mejor[3]); guardar(f"{B}/emociones.json", E)
                if os.path.exists(v := f"{B}/referencia/emociones/{n}.wav"): os.remove(v)
        for t in ("_t", "_v"):
            if os.path.exists(f"{B}/referencia/{t}.wav"): os.remove(f"{B}/referencia/{t}.wav")
        if f_ok: hecho[i] = os.path.getmtime(w)  # si fallo, se reintenta la proxima vez
        guardar(f"{d}/aprendido.json", hecho); print(i, n, f_ok, flush=True)
    actuar.referencias(); estado(d, fase="listo", error=None)


if __name__ == "__main__":
    try:
        import taller
        for n in ("disenar", "copiar"):
            if sys.argv[1] == n: getattr(taller, n)(sys.argv[2], estado); sys.exit(0)
        {"generar": generar, "mezclar": mezclar, "tiempos": tiempos, "aprender": aprender}[sys.argv[1]](sys.argv[2])
    except BaseException as e:
        if isinstance(e, SystemExit) and not e.code: sys.exit(0)
        import traceback; traceback.print_exc()
        estado(sys.argv[2], fase="error", error=str(e)[:300] or type(e).__name__); sys.exit(1)
