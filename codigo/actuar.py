"""Guion actuado: cada linea empieza con su emocion y se generan varias tomas.

  ./voz actuar guion.txt --salida nombre [--motor qwen|chatterbox] [--tomas 3] [--realce 1.0] [--subir 0]

Guion:   [queja] Tengo que denunciar a mi jefe.
         [serio|0.6] Fui a recursos humanos.        (0.6 = segundos de pausa despues)
Emociones: las de emociones.json (cada una es un fragmento real de la voz de Tito).
--realce amplia la entonacion (1.0 = nada, 1.3 = mas vivo). --subir sube el tono en semitonos.
"""
import argparse, gc, json, os, re, sys, time
import numpy as np, soundfile as sf
import voz
sys.path.insert(0, os.path.join(voz.B, "registros"))
EMO = os.path.join(voz.B, "emociones.json")


def referencias():
    """Recorta de las grabaciones originales el fragmento de cada emocion."""
    e = json.load(open(EMO, encoding="utf-8")); d = os.path.join(voz.REF, "emociones"); os.makedirs(d, exist_ok=True)
    for n, r in e.items():
        r["wav"] = os.path.join(d, n + ".wav")
        if not os.path.exists(r["wav"]):
            voz.ff("-ss", str(r["ini"]), "-to", str(r["fin"]), "-i", os.path.join(voz.REF, r["id"] + ".wav"), "-af",
                   "highpass=f=70,loudnorm=I=-20:TP=-2:LRA=11", "-ac", "1", "-ar", "24000", r["wav"])
    return e


def realzar(x, sr, k, st):
    import parselmouth
    from parselmouth.praat import call
    s = parselmouth.Sound(x.astype(np.float64), sr); m = call(s, "To Manipulation", .01, 65, 340)
    t = call(m, "Extract pitch tier"); f = s.to_pitch(None, 65, 340).selected_array["frequency"]; med = float(np.median(f[f > 0]))
    call(t, "Formula", f"min(420, {med} * (self / {med}) ^ {k} * {2 ** (st / 12)})")
    call([t, m], "Replace pitch tier")
    return call(m, "Get resynthesis (overlap-add)").values[0].astype(np.float32)


def actuar(guion, salida, motor, tomas, realce, subir, exag, cfg, temp, semilla=1):
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    if motor == "chatterbox":
        import huggingface_hub as hh
        hh.snapshot_download = lambda repo_id=None, *a, **k: os.path.join(voz.M, repo_id.split("/")[-1])
    refs, lineas = referencias(), []
    for l in filter(None, (l.strip() for l in guion.splitlines())):
        m = re.match(r"\[(\w+)(?:\|([\d.]+))?\]\s*(.+)", l)
        if not m or m[1] not in refs:
            sys.exit(f"Linea sin emocion valida ({', '.join(refs)}): {l}")
        lineas.append((m[1], float(m[2] or .35), m[3]))
    mx.set_cache_limit(256 << 20)
    faltan = any(not os.path.exists(os.path.join(voz.SAL, "tomas", salida, f"{i:02d}_{k}.wav")) for i in range(len(lineas)) for k in range(tomas))
    t0 = time.time(); mod = load_model(os.path.join(voz.M, voz.RUTAS[motor])) if faltan else None; sr = 24000
    dt = os.path.join(voz.SAL, "tomas", salida); os.makedirs(dt, exist_ok=True)
    for i, (emo, _, t) in enumerate(lineas):
        r, esp = refs[emo], len(t) / 15
        for k in range(tomas):
            if os.path.exists(f"{dt}/{i:02d}_{k}.wav"):  # reanudable
                continue
            mx.random.seed(semilla + 1000 * i + k)
            kw = (dict(ref_text=r["texto"], lang_code="spanish", temperature=temp or .9) if motor == "qwen"
                  else dict(lang_code="es", exaggeration=exag, cfg_weight=cfg, temperature=temp or .8))
            x = np.concatenate([np.array(g.audio, dtype=np.float32).reshape(-1) for g in mod.generate(
                text=t, ref_audio=r["wav"], verbose=False, max_tokens=int(max(80, esp * 60)), **kw)])
            sf.write(f"{dt}/_t.wav", voz.recorta(x, sr), sr); os.replace(f"{dt}/_t.wav", f"{dt}/{i:02d}_{k}.wav"); mx.clear_cache()
        print(f"linea {i + 1}/{len(lineas)} lista", flush=True)
    del mod; gc.collect(); mx.clear_cache()
    import expresion
    partes, info = [], []
    for i, (emo, pausa, t) in enumerate(lineas):
        c = []
        for k in range(tomas):
            f = f"{dt}/{i:02d}_{k}.wav"; dice, _ = voz.transcribir(f); d = sf.info(f).duration
            a, b = "".join(voz.norm(t)), "".join(voz.norm(dice)); m = expresion.medir(f)
            ok = a == b and .5 < d / (len(t) / 15) < 2.2
            c.append((ok, min(m["std"], 6.5), k, dice, m))
        c.sort(key=lambda z: (z[0], z[1]), reverse=True); g = c[0]
        info.append(dict(linea=t, emocion=emo, toma=g[2], exacta=g[0], dice=g[3], var_st=round(g[4]["std"], 2)))
        print(("ok   " if g[0] else "OJO  ") + json.dumps(info[-1], ensure_ascii=False), flush=True)
        x, _ = sf.read(f"{dt}/{i:02d}_{g[2]}.wav", dtype="float32"); x = x * (.08 / max(1e-4, np.sqrt((x ** 2).mean())))
        if realce != 1 or subir:
            x = realzar(x, sr, realce, subir)
        partes += [x, np.zeros(int(pausa * sr), np.float32)]
    s = os.path.join(voz.SAL, salida); sf.write(s + "_c.wav", np.concatenate(partes[:-1]), sr)
    voz.ff("-i", s + "_c.wav", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", s + ".wav"); os.remove(s + "_c.wav")
    voz.ff("-i", s + ".wav", "-b:a", "192k", s + ".mp3")
    json.dump(info, open(f"{dt}/eleccion.json", "w"), ensure_ascii=False, indent=1)
    print(f"LISTO {s}.mp3  {sf.info(s + '.wav').duration:.1f} s de audio en {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("guion"); p.add_argument("--salida", required=True); p.add_argument("--motor", choices=["qwen", "chatterbox"], default="qwen")
    p.add_argument("--tomas", type=int, default=3); p.add_argument("--realce", type=float, default=1.0); p.add_argument("--subir", type=float, default=0)
    p.add_argument("--exag", type=float, default=.8); p.add_argument("--cfg", type=float, default=.3); p.add_argument("--temp", type=float)
    a = p.parse_args()
    actuar(open(a.guion, encoding="utf-8").read(), a.salida, a.motor, a.tomas, a.realce, a.subir, a.exag, a.cfg, a.temp)
