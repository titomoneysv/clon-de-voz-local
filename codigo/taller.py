"""Taller de voces: crea una voz nueva con palabras o la copia de un audio con permiso. Lo llama obrero.py.

Deja candidatas en voces/_taller (c0.wav...). Al guardar una, queda en voces/<id>/ref.wav y voz.json.
"""
import difflib, gc, glob, os, re, time
import numpy as np, soundfile as sf
import voz
from comun import VOCES, guardar, leer
SR = 24000; T = os.path.join(VOCES, "_taller")
MUESTRA = "Mire, le voy a contar algo que casi nadie revisa. ¿Sabe qué es? ¡El dinero que se va sin avisar! Y cuando uno se da cuenta, ya es tarde."
ACENTO = "Speaks Latin American Spanish with a neutral Honduran, Central American accent, seseo, never a Spain accent. Natural, conversational and expressive, like telling a story to a friend. "


def limpiar():
    os.makedirs(T, exist_ok=True)
    for f in glob.glob(T + "/c*.wav") + glob.glob(T + "/_*.wav"): os.remove(f)
    if os.path.exists(T + "/candidatas.json"): os.remove(T + "/candidatas.json")


def disenar(d, estado):
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    p = leer(d + "/pedido.json"); limpiar(); estado(d, fase="cargando", hechas=0, total=3, error=None); mx.set_cache_limit(256 << 20)
    m = load_model(os.path.join(voz.M, "Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit")); s = int(time.time()) % 100000
    for k in range(3):
        estado(d, fase="generando", hechas=k, total=3); mx.random.seed(s + k)
        r = list(m.generate_voice_design(text=MUESTRA, instruct=ACENTO + p["instruct"], language="Spanish", max_tokens=260))
        x = voz.recorta(np.concatenate([np.array(a.audio, dtype=np.float32).reshape(-1) for a in r]), SR)
        sf.write(f"{T}/_c.wav", x, r[0].sample_rate)
        voz.ff("-i", f"{T}/_c.wav", "-af", "highpass=f=70,loudnorm=I=-20:TP=-2:LRA=11", "-ac", "1", "-ar", str(SR), f"{T}/c{k}.wav"); mx.clear_cache()
    del m; gc.collect(); mx.clear_cache(); estado(d, fase="revisando", hechas=3, total=3); C = []
    for k in range(3):
        dice = voz.transcribir(f"{T}/c{k}.wav")[0]; ig = difflib.SequenceMatcher(None, "".join(voz.norm(MUESTRA)), "".join(voz.norm(dice)), autojunk=False).ratio()
        C.append(dict(k=k, igual=round(ig, 2), texto=MUESTRA if ig > .97 else dice, seg=round(sf.info(f"{T}/c{k}.wav").duration, 1)))
    guardar(T + "/candidatas.json", dict(origen="creada", descripcion=p["descripcion"], lista=[c for c in C if c["igual"] > .85 and c["seg"] < 15]))
    if os.path.exists(f"{T}/_c.wav"): os.remove(f"{T}/_c.wav")
    estado(d, fase="listo", error=None)


def copiar(d, estado):
    """Busca en el audio subido el mejor tramo de 5 a 12 segundos con oraciones completas."""
    limpiar(); estado(d, fase="revisando", hechas=0, total=1, error=None)
    voz.ff("-t", "180", "-i", d + "/subida.bin", "-af", "highpass=f=70", "-ac", "1", "-ar", str(SR), f"{T}/_s.wav"); os.remove(d + "/subida.bin")
    x, _ = sf.read(f"{T}/_s.wav", dtype="float32"); _, P = voz.transcribir(f"{T}/_s.wav")
    fin = [k for k, p in enumerate(P) if re.search(r"[.!?]$", p["text"])] or ([len(P) - 1] if P else []); ini = [0] + [k + 1 for k in fin if k + 1 < len(P)]; op = []
    for a in ini:
        for b in fin:
            if b > a and 5 <= P[b]["end"] - P[a]["start"] <= 12:
                hueco = max([P[i + 1]["start"] - P[i]["end"] for i in range(a, b)] or [0]); s0, s1 = max(0, P[a]["start"] - .08), P[b]["end"] + .15
                y = x[int(s0 * SR):int(s1 * SR)]; op.append((-int(hueco > 1.2), -int(np.abs(y).max() > .985), round(float((y ** 2).mean() ** .5), 3), float(s0), float(s1), " ".join(p["text"] for p in P[a:b + 1])))
    if not op: raise ValueError("No encontré un tramo claro de 5 a 12 segundos. Usa un audio limpio, con una sola persona hablando y sin música")
    C, usados = [], []
    for o in sorted(op, reverse=True):
        if any(o[3] < u[1] and o[4] > u[0] for u in usados): continue
        usados.append((o[3], o[4])); k = len(C)
        voz.ff("-ss", str(o[3]), "-to", str(o[4]), "-i", f"{T}/_s.wav", "-af", "loudnorm=I=-20:TP=-2:LRA=11", "-ac", "1", "-ar", str(SR), f"{T}/c{k}.wav")
        C.append(dict(k=k, igual=1, texto=o[5], seg=round(o[4] - o[3], 1)))
        if len(C) == 3: break
    os.remove(f"{T}/_s.wav"); guardar(T + "/candidatas.json", dict(origen="copiada con permiso", descripcion="", lista=C)); estado(d, fase="listo", error=None)
