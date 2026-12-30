"""Lee un guion dirigido (de Tito, ChatGPT, Claude o MiniMe) y lo convierte en frases para la aplicacion.

Título: El cuñado        (opcionales: Título, Voz, Ritmo normal|ágil|rápido, Calidad normal|alta)
[platicando|0.5] Le debían dinero desde hace *dos* años.
[suspiro]
[serio|0.9] Abrió el banco. *Cero*.
"""
import re, unicodedata
SON = {"risita": "risita", "risa": "risita", "risas": "risita", "carcajada": "carcajada", "suspiro": "suspiro", "ja": "ironia", "ironia": "ironia"}
OTRAS = {"alegre": "energia", "feliz": "energia", "emocionado": "energia", "energico": "energia", "triste": "cansado", "enojado": "enojo", "molesto": "enojo", "sorprendido": "sorpresa",
         "burlon": "burla", "sarcastico": "burla", "ironico": "burla", "natural": "platicando", "normal": "platicando", "neutro": "platicando", "narrador": "platicando", "motivador": "motivando",
         "explicativo": "explicando", "duda": "pregunta", "chismoso": "chisme", "quejandose": "queja", "riendome": "riendo", "susurro": "chisme", "suspenso": "serio", "calma": "serio"}
RITMO = {"normal": 1.0, "agil": 1.1, "rapido": 1.2}


def llano(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn").strip()


def corta(t, tope=150):
    """Una frase larga en partes, por oraciones y luego por comas."""
    o, a = [], ""
    for f in re.split(r"(?<=[.!?…])\s+", t):
        while len(f) > 230:
            c = f.rfind(",", 40, 200); c = c if c > 0 else f.rfind(" ", 40, 200)
            if c < 0: c = 199
            if a: o.append(a); a = ""
            o.append(f[:c + 1].strip()); f = f[c + 1:].strip()
        if a and len(a) + len(f) > tope: o.append(a); a = f
        else: a = (a + " " + f).strip()
    return o + ([a] if a else [])


def leer_guion(texto, emociones, voces=()):
    """emociones: claves validas. voces: [{id, nombre}]. Devuelve titulo, voz, ritmo, tomas, lineas y avisos."""
    r = dict(titulo="", voz="tito", ritmo=1.1, tomas=3, lineas=[], avisos=[]); emo = "platicando"; malas = []
    por = "|".join(SON)
    for l in texto.replace("\r", "").replace("**", "").split("\n"):
        l = re.sub(r"^[>\-•]\s+", "", l.strip()).strip("`").strip()
        if not l or l.startswith("#") or llano(l).startswith("guion para voz"): continue
        if m := re.match(r"(t[ií]tulo|voz|ritmo|calidad)\s*:\s*(.+)$", l, re.I):
            k, v = llano(m[1]), m[2].strip()
            if k == "titulo": r["titulo"] = v[:60]
            elif k == "ritmo":
                if llano(v) in RITMO: r["ritmo"] = RITMO[llano(v)]
                else: r["avisos"].append(f"No conozco el ritmo “{v}”; usé Ágil")
            elif k == "calidad": r["tomas"] = 6 if llano(v).startswith("alt") else 3
            else:
                q = [x["id"] for x in voces if llano(v) in (llano(x["nombre"]), x["id"])]
                if q: r["voz"] = q[0]
                elif llano(v) not in ("tito", "mi voz"): r["avisos"].append(f"No existe la voz “{v}”; usé la tuya")
            continue
        pausa = None
        if m := re.match(r"\[([^\]|]+)(?:\|\s*(\d+(?:[.,]\d+)?)\s*s?\s*)?\]\s*(.*)$", l):
            k = llano(m[1]); pausa = min(3.0, float(m[2].replace(",", "."))) if m[2] else None
            if k in SON: l = f"[{k}] " + m[3]
            else:
                k = next((e for e in emociones if llano(e) == k), OTRAS.get(k)); l = m[3]
                if k in emociones: emo = k
                else: malas.append(m[1]); emo = "platicando"
        else: emo = "platicando"
        n0 = len(r["lineas"])
        for i, x in enumerate(re.split(rf"\[({por})\]", l, flags=re.I)):
            x = x.strip()
            if i % 2: r["lineas"].append(dict(emo=SON[llano(x)], texto="", pausa=.2, toma=None)); continue
            for y in re.findall(r"\[([^\]]*)\]", x): malas.append(y)
            x = re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", " ", x)).strip()
            if re.search(r"\w", x): r["lineas"] += [dict(emo=emo, texto=y, pausa=.2, toma=None) for y in corta(x)]
        if len(r["lineas"]) > n0:
            u = r["lineas"][-1]; u["pausa"] = pausa if pausa is not None else (.2 if u["emo"] in SON.values() else .4)
    for a, b in zip(r["lineas"], r["lineas"][1:]):
        if b["emo"] in SON.values() and a["emo"] not in SON.values(): a["pausa"] = min(a["pausa"], .12)
    if malas: r["avisos"].append("No reconocí estas marcas y no se leen en voz alta: " + ", ".join(sorted(set(malas))[:8]))
    return r


if __name__ == "__main__":
    E = ["platicando", "serio", "energia", "burla", "chisme"]
    p = leer_guion("""GUION PARA VOZ\nTítulo: Prueba\nVoz: Marta\nRitmo: Rápido\nCalidad: alta\n\n[Energía|0,8] ¡Hoy *sí*! Vamos.\n[suspiro]\n[inventada] Hola [susurro] amigo.\n**Texto sin marca.** [risa] Sigue.\n[serio] """ + "Una oración que se repite varias veces para llenar. " * 6, E, [dict(id="marta", nombre="Marta")])
    assert (p["titulo"], p["voz"], p["ritmo"], p["tomas"]) == ("Prueba", "marta", 1.2, 6), p
    assert p["lineas"][0]["texto"] == "¡Hoy *sí*! Vamos." and p["lineas"][0]["pausa"] == .12 and p["lineas"][0]["emo"] == "energia"
    assert p["lineas"][1]["emo"] == "suspiro" and p["lineas"][2]["texto"] == "Hola amigo." and p["lineas"][4]["emo"] == "risita"
    assert all(len(x["texto"]) <= 230 for x in p["lineas"]) and len(p["avisos"]) == 1 and "inventada" in p["avisos"][0]
    print("guion.py bien", len(p["lineas"]), "frases;", p["avisos"])
