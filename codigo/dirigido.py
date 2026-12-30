"""Voz de Tito CON DIRECCION: el modelo recibe la emocion escrita en palabras, como en ElevenLabs, y la voz sale siempre de la misma grabacion.

  .venv/bin/python dirigido.py guion.txt --salida nombre [--tomas 3] [--tomas_animo 5] [--ritmo 1.1] [--fuerza 1]

1. Quien habla: vector y codigos de 'explicando' (referencia/ancla_explicando.npz), iguales en todo el audio.
2. Como lo dice: una instruccion por animo (INS), leida por Qwen3-TTS VoiceDesign, version que si obedece instrucciones.
3. De varias tomas gana la de texto exacto y mas cercana a la melodia real de Tito en ese animo. No se dobla el tono por codigo.
"""
import argparse, gc, hashlib, json, os, sys, time
import numpy as np, soundfile as sf
import voz, parejo
sys.path.insert(0, os.path.join(voz.B, "registros"))
from medir_animos import rasgos, silabas
SR, BASE, TOPE = 24000, "explicando", 2.5
VEL = dict(platicando=1, explicando=1, motivando=1.03, energia=1.05, serio=.93, pregunta=1, sorpresa=1.04, chisme=.93, burla=.95, riendo=1, queja=1.02, enojo=1.04, cansado=.92, desahogo=.95)
VOL = dict(motivando=.8, energia=1.2, serio=-.3, sorpresa=1.2, chisme=-2, enojo=1.2, cansado=-1.2, desahogo=-.8, riendo=.4, queja=.4)


INS = dict(
    explicando="A man in his thirties explaining something useful to a friend, warm, natural, conversational, lively intonation, relaxed and confident.",
    motivando="A man encouraging a friend, warm and uplifting, growing energy, firm stress on the key words.",
    energia="An excited man full of energy, quick and bright delivery, strong stress on the key words, contagious enthusiasm.",
    serio="A man being completely honest, slower and firm, weight on each key word, calm but serious, falling endings.",
    pregunta="A curious man asking a direct question, clear rising intonation, leaning in, genuinely interested.",
    sorpresa="A man pleasantly amazed, disbelief and excitement in his voice, big melodic swings, stressing the key words, still speaking and not shouting.",
    chisme="A man sharing juicy gossip with a friend, low confidential voice, almost whispering, playful suspense, pausing before the punchline.",
    burla="A man teasing with dry sarcasm, holding back a laugh, dragging out the key words mockingly, amused smile in his voice.",
    riendo="A man telling something hilarious, laughing while he talks, bright and playful.",
    queja="A man complaining to a friend, exasperated and theatrical, whining a little, exaggerated melody.",
    enojo="A man fed up and angry, forceful voice, sharp attack on each stressed syllable, not shouting.",
    cansado="An exhausted man, slow and heavy voice, sighing, low energy, falling endings.",
    desahogo="A man opening his heart to a friend, sincere and vulnerable, soft voice, slight tremble, pauses between ideas.")
VD = "Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit"


def ltas(x):
    n, h = 2048, 512; w = np.hanning(n); X = np.array([np.abs(np.fft.rfft(x[i:i + n] * w)) ** 2 for i in range(0, max(1, len(x) - n), h)])
    X = X[X.sum(1) > X.sum(1).max() * 1e-3]; s = X.mean(0); f = np.fft.rfftfreq(n, 1 / SR); c = 100 * 2 ** (np.arange(0, 21) / 3)
    return c, np.array([10 * np.log10(s[(f >= a / 2 ** .33) & (f <= a * 2 ** .33)].mean() + 1e-12) for a in c])


def igualar(x, meta, fuerza=1., tope=8.):
    """Corrige el color promedio (tercios de octava suavizados) hacia el de la voz base. No toca tono ni tiempo."""
    c, a = ltas(x); d = meta - a; k = (c > 200) & (c < 8000); d = d - d[k].mean(); d = np.convolve(np.pad(d, 1, mode="edge"), [.25, .5, .25], "valid"); d = np.clip(d * fuerza, -tope, tope)
    N = 1 << int(np.ceil(np.log2(len(x) + SR))); f = np.fft.rfftfreq(N, 1 / SR); g = np.interp(np.log2(np.maximum(f, 20)), np.log2(c), d)
    y = np.fft.irfft(np.fft.rfft(x, N) * 10 ** (g / 20), N)[:len(x)]; return (y * np.sqrt((x ** 2).mean() / ((y ** 2).mean() + 1e-12))).astype(np.float32)


def unidades(ls, tope=190):
    """Devuelve [(animo, [(orden, linea)...])]. Lo neutro de cada seccion se genera junto para que no arranque agudo; cada animo, en su propio tramo."""
    U, neutro, prev, n = [], None, None, 0
    for l in ls:
        if l is None: neutro = prev = None; continue
        e = BASE if l[0] == "platicando" else l[0]
        if e == BASE:
            if neutro is None or sum(len(q[1][2]) for q in neutro[1]) + len(l[2]) > tope: neutro = (e, []); U.append(neutro)
            neutro[1].append((n, l)); prev = None
        elif prev and prev[0] == e and sum(len(q[1][2]) for q in prev[1]) + len(l[2]) < tope: prev[1].append((n, l))
        else: prev = (e, [(n, l)]); U.append(prev)
        n += 1
    return U


def clave(e, t): return e[:4] + "_" + hashlib.md5((e + INS[e] + t).encode()).hexdigest()[:8]


def main():
    p = argparse.ArgumentParser(); p.add_argument("guion"); p.add_argument("--salida", required=True); p.add_argument("--tomas", type=int, default=3); p.add_argument("--tomas_animo", type=int, default=4)
    p.add_argument("--ritmo", type=float, default=1.1); p.add_argument("--fuerza", type=float, default=1); a = p.parse_args(); t0 = time.time()
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    em = json.load(open(os.path.join(voz.B, "emociones.json"), encoding="utf-8")); med = json.load(open(os.path.join(voz.B, "registros/animos_medidos.json"))); U = unidades(parejo.leer(open(a.guion, encoding="utf-8").read()))
    U = [(e, [q[0] for q in g], [q[1] for q in g], " ".join(q[1][2] for q in g)) for e, g in U]; T = lambda e: a.tomas if e == BASE else a.tomas_animo
    dt = os.path.join(voz.SAL, "tomas", "dirigido"); os.makedirs(dt, exist_ok=True); tmp = f"{dt}/_{os.getpid()}"; f = lambda u, k: f"{dt}/{clave(u[0], u[3])}_{k}.wav"; mx.set_cache_limit(128 << 20); fi = f"{dt}/ident.json"; ident = json.load(open(fi)) if os.path.exists(fi) else {}
    falta = [(u, k) for u in sorted(U, key=lambda u: u[0]) for k in range(T(u[0])) if not os.path.exists(f(u, k))]; txt = em[BASE]["texto"]
    if falta:
        z = np.load(os.path.join(voz.REF, "ancla_explicando.npz")); v, c = mx.array(z["v"]), mx.array(z["c"]); mod = load_model(os.path.join(voz.M, VD)); mod.speaker_encoder = mod.speaker_encoder or (lambda *_: None)
        mod.extract_speaker_embedding = lambda *_, **__: v; prep = mod._prepare_icl_generation_inputs; orden = [None]; ref = mx.zeros((SR,)); cod = lambda t: mx.array(mod.tokenizer.encode(t))[None, :]
        def con_instruccion(*x, **y):
            mod._icl_cache.clear(); mod._icl_cache[(txt, (ref.size, float(ref.sum())))] = (c, cod(f"<|im_start|>assistant\n{txt}<|im_end|>\n")[:, 3:-2]); h, *r = prep(*x, **y)
            i = mod.talker.text_projection(mod.talker.get_text_embeddings()(cod(f"<|im_start|>user\n{orden[0]}<|im_end|>\n"))); return (mx.concatenate([i.astype(h.dtype), h], axis=1), *r)
        mod._prepare_icl_generation_inputs = con_instruccion
        for j, (u, k) in enumerate(falta):
            e, _, _, t = u; mx.random.seed(7 + int(clave(e, t)[-6:], 16) + k)
            orden[0] = INS[e]; x = np.concatenate([np.array(q.audio, dtype=np.float32).reshape(-1) for q in mod._generate_icl(text=t, ref_audio=ref, ref_text=txt, language="spanish", temperature=.8, top_k=50, top_p=1., repetition_penalty=1.5, max_tokens=int(max(80, len(t) / 11 * 40)), verbose=False)])
            x = voz.recorta(x, SR); sf.write(tmp + "t.wav", x, SR); os.replace(tmp + "t.wav", f(u, k)); mx.clear_cache()
            print(f"toma {j + 1}/{len(falta)} {e} {time.time() - t0:.0f} s", flush=True)
        del mod, prep; gc.collect(); mx.clear_cache()
    C = {}
    for n, u in enumerate(U):
        C[n] = []
        for k in range(T(u[0])):
            w = f(u, k); jf = w[:-4] + ".json"
            if os.path.exists(jf): q = json.load(open(jf))
            else:
                x, _ = sf.read(w, dtype="float32"); dice, pal = voz.transcribir(w); c, sim = parejo.cortes(pal, u[2], x, SR); q = rasgos(x, SR); q["sil"] = silabas(u[3]) / max(.3, q["hab"]); L = [0] + (c or []) + [len(x)]
                q.update(sim=sim, c=None if c is None else [int(z) for z in c], dice=dice, hzs=[rasgos(voz.recorta(x[L[j]:L[j + 1]], SR), SR)["hz"] for j in range(len(L) - 1)]); json.dump(q, open(jf, "w"), ensure_ascii=False)
            q["k"] = k; q["id"] = ident.get(os.path.basename(w), .985); C[n].append(q)
    nuevas = [f(u, k) for u in U for k in range(T(u[0])) if os.path.basename(f(u, k)) not in ident]
    if nuevas:
        voz.__dict__.pop("_W", None); gc.collect(); mx.clear_cache(); mod = load_model(os.path.join(voz.M, voz.RUTAS["qwen"])); n1 = lambda v: v / np.linalg.norm(v); anc = n1(np.load(os.path.join(voz.REF, "ancla_explicando.npz"))["v"].reshape(-1))
        for w in nuevas: ident[os.path.basename(w)] = float(n1(np.array(mod.extract_speaker_embedding(mx.array(sf.read(w, dtype="float32")[0])).astype(mx.float32)).reshape(-1)) @ anc)
        json.dump(ident, open(fi, "w")); del mod; gc.collect(); mx.clear_cache()
        for v_ in C.values():
            for q in v_: q["id"] = ident[os.path.basename(f(U[[n for n in C if C[n] is v_][0]], q["k"]))]
    B = [q for n, u in enumerate(U) if u[0] == BASE for q in C[n] if q["sim"] > .95] or [q for v in C.values() for q in v]; T0, R0 = np.median([h for q in B for h in q["hzs"]]), np.median([q["rango"] for q in B]); mb = med[BASE]; st = lambda h: 12 * np.log2(h / T0)
    colores = np.mean([ltas(sf.read(f(u, q["k"]), dtype="float32")[0])[1] for n, u in enumerate(U) if u[0] == BASE for q in C[n]], 0); tono, piezas, info = {}, {}, []
    for n in sorted(C, key=lambda n: (U[n][0] != BASE, U[n][1][0])):
        e, orden, ls, _ = U[n]; alt = float(np.clip(12 * np.log2(med[e]["hz"] / mb["hz"]) * .8, -2, 5)) * a.fuerza; rg = R0 * float(np.clip(med[e]["rango"] / mb["rango"], .7, 1.7)); ant = tono.get(orden[0] - 1)
        def nota(q):
            z = [st(h) for h in q["hzs"]]; o = (q["c"] is None, round(1 - q["sim"], 2)); peor = max(max(0, abs(v - alt) - TOPE) for v in z)
            if e == BASE: return (*o, peor * 3 + np.mean(np.abs(z)) + max(0, R0 - q["rango"]) * .3)
            return (*o, peor * 3 + abs(np.mean(z) - alt) + (max(0, rg - q["rango"]) if rg >= R0 else abs(rg - q["rango"])) * .5 + (max(0, abs(z[0] - ant) - 5) if ant is not None else 0) + (1 - q["id"]) * 60)
        q = min(C[n], key=nota); x, _ = sf.read(f(U[n], q["k"]), dtype="float32"); x = igualar(x, colores, .7, 5); x = x * (.08 / np.sqrt((x ** 2).mean())); L = [0] + (q["c"] or []) + [len(x)]; ok = q["c"] is not None
        info.append(dict(orden=orden, animo=e, k=q["k"], sim=round(q["sim"], 3), st=[round(float(st(h)), 1) for h in q["hzs"]], meta_st=round(alt, 1), rango=round(q["rango"], 1), meta_rango=round(rg, 1), id=round(q["id"], 3), dice=q["dice"])); print(json.dumps(info[-1], ensure_ascii=False), flush=True)
        for j, l in enumerate(ls if ok else ls[-1:]):
            y = voz.recorta(x[L[j]:L[j + 1]] if ok else x, SR, .002); m = int(.008 * SR); y = y * 10 ** (VOL.get(l[0], 0) / 20); y[:m] *= np.linspace(0, 1, m); y[-m:] *= np.linspace(1, 0, m); o = orden[j] if ok else orden[0]
            sf.write(tmp + "a.wav", y, SR); voz.ff("-i", tmp + "a.wav", "-af", f"atempo={VEL[l[0]] * a.ritmo:.3f}", "-ar", str(SR), tmp + "b.wav"); y, _ = sf.read(tmp + "b.wav", dtype="float32"); piezas[o] = np.concatenate([y, np.zeros(int(l[1] * SR), np.float32)]); tono[o] = float(st(q["hzs"][min(j, len(q["hzs"]) - 1)]))
    s = os.path.join(voz.SAL, a.salida); sf.write(s + "_c.wav", np.concatenate([piezas[o] for o in sorted(piezas)]), SR); voz.ff("-i", s + "_c.wav", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", s + ".wav"); voz.ff("-i", s + ".wav", "-b:a", "192k", s + ".mp3")
    json.dump(info, open(s + "_eleccion.json", "w"), ensure_ascii=False, indent=1)
    for z in (s + "_c.wav", tmp + "a.wav", tmp + "b.wav", tmp + "r.wav"):
        if os.path.exists(z): os.remove(z)
    print(f"tonos por frase {[round(tono[o], 1) for o in sorted(tono)]}\nLISTO {s}.mp3 {sf.info(s + '.wav').duration:.1f} s de audio en {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__": main()
