"""Grabador local de voz. Solo escucha en 127.0.0.1; nada sale de la Mac."""
import http.server, json, os, re, sys, datetime, shutil

BASE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(BASE, "referencia")
PUERTO = 8797
FRASES = json.load(open(os.path.join(BASE, "frases.json"), encoding="utf-8"))
IDS = {f["id"] for f in FRASES}


class H(http.server.BaseHTTPRequestHandler):
    def _ok(self, cuerpo, tipo="application/json; charset=utf-8", cod=200):
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _local(self):
        return self.headers.get("Host", "") in (f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}")

    def do_GET(self):
        if not self._local():
            return self._ok(b"{}", cod=403)
        if self.path == "/":
            return self._ok(open(os.path.join(BASE, "grabador.html"), "rb").read(), "text/html; charset=utf-8")
        if self.path == "/frases":
            hechas = [i for i in IDS if os.path.exists(os.path.join(DEST, i + ".wav"))]
            return self._ok(json.dumps({"frases": FRASES, "hechas": hechas}).encode())
        self._ok(b"{}", cod=404)

    def do_POST(self):
        origen = self.headers.get("Origin", "")
        if not self._local() or origen not in (f"http://127.0.0.1:{PUERTO}", f"http://localhost:{PUERTO}"):
            return self._ok(b"{}", cod=403)
        m = re.fullmatch(r"/guardar/([a-z0-9]+)", self.path)
        n = int(self.headers.get("Content-Length", 0))
        if not m or m.group(1) not in IDS or not 1000 < n < 40_000_000:
            return self._ok(b"{}", cod=400)
        datos = self.rfile.read(n)
        if datos[:4] != b"RIFF":
            return self._ok(b"{}", cod=400)
        ruta = os.path.join(DEST, m.group(1) + ".wav")
        if os.path.exists(ruta):  # nunca se pierde una toma anterior
            ant = os.path.join(DEST, "tomas_anteriores")
            os.makedirs(ant, exist_ok=True)
            shutil.move(ruta, os.path.join(ant, f"{m.group(1)}_{datetime.datetime.now():%Y%m%d_%H%M%S}.wav"))
        with open(ruta, "wb") as f:
            f.write(datos)
        self._ok(b'{"ok":true}')

    def log_message(self, *a):
        pass


os.makedirs(DEST, exist_ok=True)
print(f"http://127.0.0.1:{PUERTO}", flush=True)
http.server.ThreadingHTTPServer(("127.0.0.1", PUERTO), H).serve_forever()
