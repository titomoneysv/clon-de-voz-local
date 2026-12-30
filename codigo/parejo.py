"""Voz pareja: una sola grabacion de referencia para todo el audio y la emocion por programacion.

  .venv/bin/python parejo.py guion.txt --salida nombre [--ref explicando] [--tomas 3] [--ritmo 1.1]

Mismo formato de guion. Las frases se generan juntas, en parrafos, y se corta por los tiempos de cada palabra.
La emocion solo cambia pausa, velocidad (hasta 5 %) y volumen (hasta 1.5 dB). No toca el timbre.
"""
import argparse, difflib, gc, json, os, re, sys, time
import numpy as np, soundfile as sf
import voz
# emocion: (velocidad, volumen en dB)
E = dict(platicando=(1, 0), explicando=(1, 0), motivando=(1.02, .8), energia=(1.04, 1.2), serio=(.96, -.3), pregunta=(1, .3), sorpresa=(1.03, 1),
         chisme=(.97, -1.5), burla=(1, 0), riendo=(1.02, .4), queja=(1.01, .4), enojo=(1.03, 1.2), cansado=(.95, -1.2), desahogo=(.96, -.8))
NUM = {str(i): n for i, n in enumerate("cero uno dos tres cuatro cinco seis siete ocho nueve diez".split())}


def leer(t):
    o = []
    for l in t.splitlines():
        if l.startswith("#"): o.append(None); continue
        m = re.match(r"\[(\w+)(?:\|([\d.]+))?\]\s*(.+)", l.strip())
        if m:
            e = m[1].replace("í", "i"); assert e in E, l
            o.append((e, float(m[2] or .4), m[3].replace("*", "")))
    return o


def parrafos(ls, tope=190):
    g = [[]]
    for l in ls:
        if l is None or (g[-1] and sum(len(x[2]) for x in g[-1]) + len(l[2]) > tope): g.append([])
        if l: g[-1].append(l)
    return [x for x in g if x]


def medir(x, sr):
    import parselmouth
    p = parselmouth.Sound(x.astype(np.float64), sr).to_pitch(None, 65, 340).selected_array["frequency"]; p = p[p > 0]
    S = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; f = np.fft.rfftfreq(len(x), 1 / sr); b = lambda a, c: S[(f >= a) & (f < c)].sum()
    return float(np.median(p)), float(10 * np.log10(b(2000, 8000) / b(100, 1000)))


def cortes(pal, lineas, x, sr):
    """Segundo donde termina cada linea, en el punto mas callado entre sus palabras."""
    dicho = [(NUM.get(w, w), p) for p in pal for w in voz.norm(p["text"])]; meta = [w for l in lineas for w in voz.norm(l[2])]
    s = difflib.SequenceMatcher(None, meta, [d[0] for d in dicho], autojunk=False); mapa = {a + i: b + i for a, b, n in s.get_matching_blocks() for i in range(n)}
    o, k = [], 0
    for l in lineas[:-1]:
        k += len(voz.norm(l[2])); a, b = mapa.get(k - 1), mapa.get(k)
        if a is None or b is None: a, b = next((mapa[q] for q in range(k - 1, max(-1, k - 4), -1) if q in mapa), None), next((mapa[q] for q in range(k, k + 3) if q in mapa), None)
        if a is None or b is None: return None, s.ratio()
        t0, t1 = dicho[a][1]["end"] - .08, dicho[b][1]["start"] + .12; i0, i1 = int(max(0, t0) * sr), int(t1 * sr); h = int(.02 * sr)
        r = [(float((x[i:i + h] ** 2).mean()), i) for i in range(i0, max(i0 + 1, i1 - h), h // 2)]; o.append(min(r)[1] + h // 2)
    return o, s.ratio()


def main():
    p = argparse.ArgumentParser(); p.add_argument("guion"); p.add_argument("--salida", required=True); p.add_argument("--ref", default="explicando")
    p.add_argument("--tomas", type=int, default=3); p.add_argument("--ritmo", type=float, default=1.1); a = p.parse_args()
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    r = json.load(open(os.path.join(voz.B, "emociones.json"), encoding="utf-8"))[a.ref]; wav = os.path.join(voz.REF, "emociones", a.ref + ".wav")
    G = parrafos(leer(open(a.guion, encoding="utf-8").read())); dt = os.path.join(voz.SAL, "tomas", a.salida); os.makedirs(dt, exist_ok=True); sr = 24000; t0 = time.time()
    f = lambda i, k: f"{dt}/{i:02d}_{k}.wav"; mod = None; mx.set_cache_limit(256 << 20)
    for i, g in enumerate(G):
        t = " ".join(l[2] for l in g)
        for k in range(a.tomas):
            if os.path.exists(f(i, k)): continue
            mod = mod or load_model(os.path.join(voz.M, voz.RUTAS["qwen"])); mx.random.seed(1 + 1000 * i + k)
            x = np.concatenate([np.array(q.audio, dtype=np.float32).reshape(-1) for q in mod.generate(text=t, ref_audio=wav, ref_text=r["texto"], lang_code="spanish",
                                temperature=.8, verbose=False, max_tokens=int(max(80, len(t) / 15 * 60)))])
            sf.write(f"{dt}/_t.wav", voz.recorta(x, sr), sr); os.replace(f"{dt}/_t.wav", f(i, k)); mx.clear_cache()
        print(f"parrafo {i + 1}/{len(G)} listo", flush=True)
    del mod; gc.collect(); mx.clear_cache(); C = []
    for i, g in enumerate(G):
        for k in range(a.tomas):
            x, _ = sf.read(f(i, k), dtype="float32"); dice, pal = voz.transcribir(f(i, k)); c, sim = cortes(pal, g, x, sr); h, b = medir(x, sr)
            C.append(dict(i=i, k=k, sim=sim, c=c, tono=h, brillo=b, dice=dice))
    bien = [q for q in C if q["sim"] > .97 and q["c"] is not None] or C; T, B = np.median([q["tono"] for q in bien]), np.median([q["brillo"] for q in bien]); out, info = [], []
    for i, g in enumerate(G):
        q = min((q for q in C if q["i"] == i), key=lambda q: (q["c"] is None, round(1 - q["sim"], 2), abs(12 * np.log2(q["tono"] / T)) + abs(q["brillo"] - B) / 3))
        x, _ = sf.read(f(i, q["k"]), dtype="float32"); x = x * (.08 / np.sqrt((x ** 2).mean())); L = [0] + (q["c"] or []) + [len(x)]
        info.append({z: q[z] for z in ("i", "k", "sim", "tono", "brillo", "dice")}); print(json.dumps(info[-1], ensure_ascii=False), flush=True)
        for j, l in enumerate(g if q["c"] is not None else [g[-1]]):
            y = voz.recorta(x[L[j]:L[j + 1]] if q["c"] is not None else x, sr, .002); v, db = E[l[0]]; n = int(.008 * sr); y = y * 10 ** (db / 20); y[:n] *= np.linspace(0, 1, n); y[-n:] *= np.linspace(1, 0, n)
            sf.write(f"{dt}/_a.wav", y, sr); voz.ff("-i", f"{dt}/_a.wav", "-af", f"atempo={v * a.ritmo:.3f}", "-ar", str(sr), f"{dt}/_b.wav"); y, _ = sf.read(f"{dt}/_b.wav", dtype="float32")
            out += [y, np.zeros(int(l[1] * sr), np.float32)]
    s = os.path.join(voz.SAL, a.salida); sf.write(s + "_c.wav", np.concatenate(out[:-1]), sr)
    voz.ff("-i", s + "_c.wav", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", s + ".wav"); voz.ff("-i", s + ".wav", "-b:a", "192k", s + ".mp3")
    for z in (s + "_c.wav", f"{dt}/_a.wav", f"{dt}/_b.wav"): os.remove(z)
    json.dump(info, open(f"{dt}/eleccion.json", "w"), ensure_ascii=False, indent=1); print(f"LISTO {s}.mp3 {sf.info(s + '.wav').duration:.1f} s de audio en {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__": main()
