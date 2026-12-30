"""Trae audios o videos donde habla Tito: carpeta Musica, Voz de Tito, Mis audios para entrenar.
Los convierte a referencia/x*.wav y dice cuales sirven. Uso: importar.py [archivo a revisar sin importar]"""
import glob, hashlib, json, os, sys
import numpy as np, soundfile as sf
import voz
B = os.path.dirname(os.path.abspath(__file__))
C = os.path.expanduser("~/Music/Voz de Tito/Mis audios para entrenar")
EXT = (".m4a", ".mp3", ".wav", ".aac", ".flac", ".ogg", ".opus", ".mp4", ".mov", ".aiff", ".caf")


def revisar(f):
    x, sr = sf.read(f, dtype="float32")
    h = sr // 50
    n = len(x) // h
    if n < 150:
        return "muy corto", {}
    db = 20 * np.log10(np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-7)
    habla, piso = float(np.percentile(db, 90)), float(np.percentile(db, 8))
    y = x[:sr * 60]
    s = np.abs(np.fft.rfft(y)) ** 2
    fr = np.fft.rfftfreq(len(y), 1 / sr)
    alto = float(s[(fr > 8300) & (fr < 11500)].sum() / s[(fr > 1000) & (fr < 4000)].sum())
    sat = float((np.abs(x) > .985).mean())
    d = dict(minutos=round(len(x) / sr / 60, 2), sobre_ruido=round(habla - piso), agudos=round(10 * np.log10(alto + 1e-12)), saturado=round(sat * 100, 3))
    if sat > .001:
        return "saturado", d
    if habla - piso < 20:
        return "ruido o musica de fondo", d
    if d["agudos"] < -27:
        return "calidad de telefono o WhatsApp", d
    return "sirve", d


def convertir(f, t):
    voz.ff("-i", f, "-vn", "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", t)


def main():
    os.makedirs(C, exist_ok=True)
    reg = f"{B}/registros/importados.json"
    R = json.load(open(reg)) if os.path.exists(reg) else {}
    t = f"{B}/registros/_imp.wav"
    for f in sorted(glob.glob(C + "/**/*", recursive=True)):
        if not f.lower().endswith(EXT):
            continue
        k = hashlib.sha1(open(f, "rb").read()).hexdigest()[:10]
        if k in R:
            continue
        convertir(f, t)
        v, d = revisar(t)
        R[k] = dict(archivo=os.path.basename(f), veredicto=v, **d)
        if v == "sirve":
            os.replace(t, f"{B}/referencia/x{k}.wav")
        json.dump(R, open(reg, "w"), ensure_ascii=False, indent=1)
    for r in R.values():
        print(r)
    print("minutos que sirven:", round(sum(r.get("minutos", 0) for r in R.values() if r["veredicto"] == "sirve"), 1))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            convertir(f, f"{B}/registros/_prueba.wav")
            print(os.path.basename(f), revisar(f"{B}/registros/_prueba.wav"))
    else:
        main()
