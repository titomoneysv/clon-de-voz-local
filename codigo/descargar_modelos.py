"""Descarga los modelos a ./modelos, reanudable y con verificacion de tamano."""
import json, os, subprocess, sys, urllib.request
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelos")
REPOS = ["mlx-community/whisper-large-v3-turbo-asr-fp16", "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit", "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-8bit",
         "mlx-community/S3TokenizerV2", "mlx-community/chatterbox-multilingual-v3"]
mal = 0
for r in REPOS:
    try:
        with urllib.request.urlopen(f"https://huggingface.co/api/models/{r}?blobs=true", timeout=40) as x:
            info = json.load(x)
    except Exception as e:
        print("FALLO", r, e, flush=True); mal += 1; continue
    print(r, info["sha"][:10], (info.get("cardData") or {}).get("license"), flush=True)
    for a in info["siblings"]:
        n, t = a["rfilename"], a.get("size")
        if n.startswith(".git") or ".." in n:
            continue
        d = os.path.join(B, r.split("/")[1], n)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        for _ in range(6):
            if os.path.exists(d) and os.path.getsize(d) == t:
                break
            subprocess.run(["curl", "-sSL", "--fail", "-C", "-", "--retry", "5", "-o", d,
                            f"https://huggingface.co/{r}/resolve/{info['sha']}/{n}"])
        ok = os.path.exists(d) and os.path.getsize(d) == t
        mal += not ok
        print("  ", "ok" if ok else "FALLO", n, t, flush=True)
print("TERMINADO, fallos:", mal, flush=True)
