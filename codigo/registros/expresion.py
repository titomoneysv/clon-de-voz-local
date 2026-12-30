"""Mide entonacion: variacion de tono (semitonos), rango, dinamica y ritmo."""
import sys, os, glob
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, B); os.chdir(B)   # la carpeta del programa, este donde este
import voz, numpy as np, soundfile as sf, parselmouth


def medir(f):
    tmp = "/tmp/vt_x.wav"; voz.ff("-i", f, "-ac", "1", "-ar", "24000", "-af", "loudnorm=I=-20:TP=-2", tmp)
    s = parselmouth.Sound(tmp)
    p = s.to_pitch_ac(time_step=.01, pitch_floor=65, pitch_ceiling=320, voicing_threshold=.55)
    h = p.selected_array["frequency"]; v = h[h > 0]
    st = 12 * np.log2(v / np.median(v)); st = st[np.abs(st) < 14]
    x = s.values[0]; n = len(x) // 480; e = 20 * np.log10(np.sqrt((x[:n * 480].reshape(n, 480) ** 2).mean(1)) + 1e-6)
    act = e[e > e.max() - 35]
    return dict(hz=float(np.median(v)), std=float(st.std()), rango=float(np.percentile(st, 95) - np.percentile(st, 5)),
                din=float(act.std()), pausa=float((e < e.max() - 35).mean() * 100), seg=s.duration)


if __name__ == "__main__":
    print(f"{'archivo':28}{'Hz':>6}{'var_st':>8}{'rango_st':>9}{'din_dB':>8}{'pausa%':>8}{'seg':>6}")
    for f in sys.argv[1:]:
        m = medir(f)
        print(f"{os.path.basename(f)[:27]:28}{m['hz']:6.0f}{m['std']:8.2f}{m['rango']:9.1f}{m['din']:8.1f}{m['pausa']:8.0f}{m['seg']:6.1f}")
