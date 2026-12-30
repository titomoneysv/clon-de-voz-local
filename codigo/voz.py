"""Voz de Tito, 100 % local.

  ./voz preparar                                  limpia y transcribe las grabaciones de referencia/
  ./voz decir "texto" [--motor qwen|chatterbox] [--ref a2] [--salida nombre] [--semilla 1]
  ./voz decir --archivo guion.txt ...
  ./voz tiempos audio.wav                         tiempos por palabra (JSON)

Uso exclusivo de Tito con su propia voz. Marcar el contenido como sintetico al publicarlo.
"""
import argparse, difflib, gc, glob, json, os, re, subprocess, sys, time, unicodedata
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
import numpy as np, soundfile as sf
import imageio_ffmpeg

B = os.path.dirname(os.path.abspath(__file__))
M = os.path.join(B, "modelos")
REF, LIMPIA, SAL = (os.path.join(B, d) for d in ("referencia", "referencia/limpia", "salidas"))
RUTAS = {"qwen": "Qwen3-TTS-12Hz-1.7B-Base-8bit", "chatterbox": "chatterbox-multilingual-v3",
         "whisper": "whisper-large-v3-turbo-asr-fp16"}
FF = imageio_ffmpeg.get_ffmpeg_exe()


def ff(*a):
    r = subprocess.run([FF, "-hide_banner", "-nostdin", "-y", *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg: " + r.stderr[-600:])
    return r.stderr


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.findall(r"[a-z0-9]+", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def transcribir(wav):
    from mlx_audio.stt.utils import load_model
    global _W
    if "_W" not in globals():
        _W = load_model(os.path.join(M, RUTAS["whisper"]))
    r = _W.generate(wav, language="es", word_timestamps=True)
    seg = r.segments or []
    pal = [{"text": w["word"].strip(), "start": round(float(w["start"]), 3), "end": round(float(w["end"]), 3)}
           for s in seg for w in (s.get("words") or [])]
    return r.text.strip(), pal


def preparar():
    """Localiza dentro de cada grabacion la mejor lectura de la frase y la recorta."""
    os.makedirs(LIMPIA, exist_ok=True)
    fr = {f["id"]: f for f in json.load(open(os.path.join(B, "frases.json"), encoding="utf-8"))}
    inf = {}
    for w in sorted(glob.glob(os.path.join(REF, "*.wav"))):
        i = os.path.basename(w)[:-4]
        tmp = os.path.join(LIMPIA, "_t.wav")
        ff("-i", w, "-af", "highpass=f=70", "-ac", "1", "-ar", "24000", tmp)
        txt, pal = transcribir(tmp)
        meta, dicho = norm(fr[i]["texto"]), [(" ".join(norm(p["text"])), p) for p in pal]
        dicho = [d for d in dicho if d[0]]
        n, mejor = len(meta), (0, 0, 0)
        for a in range(len(dicho)):
            for L in {n - 3, n - 1, n, n + 1, n + 3}:
                if L > 0 and a + L <= len(dicho):
                    s = difflib.SequenceMatcher(None, meta, [d[0] for d in dicho[a:a + L]], autojunk=False).ratio()
                    if s > mejor[0]:
                        mejor = (s, a, a + L)
        if not mejor[0]:
            inf[i] = {"coincidencia": 0, "transcripcion": txt}; continue
        sel = [d[1] for d in dicho[mejor[1]:mejor[2]]]
        cortes = [k for k, p in enumerate(sel) if re.search(r"[.!?]$", p["text"]) and 5 < p["end"] - sel[0]["start"] <= 13]
        if sel[-1]["end"] - sel[0]["start"] > 13:
            sel = sel[:(cortes[-1] + 1) if cortes else sum(p["end"] - sel[0]["start"] <= 13 for p in sel)]
        ini, fin = max(0, sel[0]["start"] - .12), sel[-1]["end"] + .25
        ff("-ss", f"{ini:.3f}", "-to", f"{fin:.3f}", "-i", tmp, "-af",
           "loudnorm=I=-20:TP=-2:LRA=11", "-ar", "24000", os.path.join(LIMPIA, i + ".wav"))
        inf[i] = {"coincidencia": round(mejor[0], 3), "segundos": round(fin - ini, 2),
                  "texto": " ".join(p["text"] for p in sel), "guion": fr[i]["texto"]}
        print(i, inf[i]["coincidencia"], inf[i]["segundos"], inf[i]["texto"], flush=True)
    if os.path.exists(os.path.join(LIMPIA, "_t.wav")):
        os.remove(os.path.join(LIMPIA, "_t.wav"))
    json.dump(inf, open(os.path.join(LIMPIA, "indice.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def trozos(t, tope=230):
    """Une oraciones hasta el tope; corta por parrafo."""
    out = []
    for par in re.split(r"\n+", t.strip()):
        act = ""
        for o in re.split(r"(?<=[.!?…])\s+", par.strip()):
            if act and len(act) + len(o) > tope:
                out.append(act); act = o
            else:
                act = (act + " " + o).strip()
        if act:
            out.append(act)
    return out


def recorta(x, sr, umbral=.008):
    f = max(1, int(sr * .02)); n = len(x) // f
    e = np.sqrt((x[:n * f].reshape(n, f) ** 2).mean(1)); q = np.flatnonzero(e > umbral)
    return x if not len(q) else x[max(0, q[0] * f - int(.05 * sr)):(q[-1] + 1) * f + int(.12 * sr)]


def decir(texto, motor, ref, salida, semilla, temp=None, exag=.5, cfg=.5):
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    if motor == "chatterbox":  # usa la copia local del tokenizador, sin internet
        import huggingface_hub as hh
        hh.snapshot_download = lambda repo_id=None, *a, **k: os.path.join(M, repo_id.split("/")[-1])
    ind = json.load(open(os.path.join(LIMPIA, "indice.json"), encoding="utf-8"))
    wref = os.path.join(LIMPIA, ref + ".wav")
    t0 = time.time(); mod = load_model(os.path.join(M, RUTAS[motor])); tc = time.time() - t0
    sr, partes, t0 = mod.sample_rate, [], time.time()
    for k, t in enumerate(trozos(texto)):
        if motor == "qwen":
            kw = dict(ref_audio=wref, ref_text=ind[ref]["texto"], lang_code="spanish")
            if temp: kw["temperature"] = temp
        else:
            kw = dict(ref_audio=wref, lang_code="es", exaggeration=exag, cfg_weight=cfg, temperature=temp or .8)
        esperado = len(t) / 15  # s aproximados a ritmo normal
        for intento in range(4):
            mx.random.seed(semilla + k + 100 * intento)
            x = recorta(np.concatenate([np.array(r.audio, dtype=np.float32).reshape(-1) for r in mod.generate(
                text=t, verbose=False, max_tokens=int(min(1000, max(80, esperado * 60))), **kw)]), sr)
            if .5 * esperado < len(x) / sr < 2.2 * esperado:
                break
            print(f"trozo {k}: duracion rara ({len(x) / sr:.1f} s, esperado {esperado:.1f}); reintento", flush=True)
        else:
            sys.exit(f"No salio bien el trozo {k}: {t}")
        partes += [x, np.zeros(int(sr * .28), np.float32)]
        mx.clear_cache()
    x = np.concatenate(partes[:-1]); tg = time.time() - t0
    os.makedirs(SAL, exist_ok=True); s = os.path.join(SAL, salida)
    sf.write(s + "_crudo.wav", x, sr)
    ff("-i", s + "_crudo.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", s + ".wav")
    ff("-i", s + ".wav", "-b:a", "192k", s + ".mp3"); os.remove(s + "_crudo.wav")
    print(json.dumps({"archivo": s + ".mp3", "motor": motor, "ref": ref, "segundos": round(len(x) / sr, 1),
                      "carga_s": round(tc, 1), "generacion_s": round(tg, 1),
                      "memoria_pico_GB": round(mx.get_peak_memory() / 1e9, 2)}, ensure_ascii=False), flush=True)
    del mod; gc.collect(); mx.clear_cache()
    return s + ".wav"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q = p.add_subparsers(dest="c", required=True)
    q.add_parser("preparar")
    d = q.add_parser("decir"); d.add_argument("texto", nargs="?"); d.add_argument("--archivo")
    d.add_argument("--motor", choices=["qwen", "chatterbox"], default="qwen"); d.add_argument("--ref", default="a1")
    d.add_argument("--salida", default=time.strftime("voz_%Y%m%d_%H%M%S")); d.add_argument("--semilla", type=int, default=1)
    d.add_argument("--temp", type=float); d.add_argument("--exag", type=float, default=.5); d.add_argument("--cfg", type=float, default=.5)
    t = q.add_parser("tiempos"); t.add_argument("audio")
    a = p.parse_args()
    if a.c == "preparar":
        preparar()
    elif a.c == "decir":
        tx = open(a.archivo, encoding="utf-8").read() if a.archivo else a.texto
        if not tx: p.error("falta el texto")
        decir(tx, a.motor, a.ref, a.salida, a.semilla, a.temp, a.exag, a.cfg)
    else:
        tx, pal = transcribir(a.audio)
        json.dump({"text": tx, "words": pal}, open(os.path.splitext(a.audio)[0] + "_tiempos.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(tx)
