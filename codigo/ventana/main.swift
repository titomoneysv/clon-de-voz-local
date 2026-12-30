// Ventana propia de Voz de Tito: muestra la aplicacion local (127.0.0.1:8798) sin navegador.
// No guarda datos ni sale a internet. Si la aplicacion no esta encendida, la enciende igual que el lanzador anterior.
// Compilar: ventana/construir.sh
import Cocoa
import WebKit

let SITIO = "http://127.0.0.1:8798"
let BASE = NSHomeDirectory() + "/Projects/voz-tito"
let REGISTRO = NSHomeDirectory() + "/Library/Logs/VozDeTito.log"
let SERVICIO = "com.tito.vozdetito.servidor"   // servicio de launchd que mantiene encendida la aplicacion (servicio/instalar.sh)

func anotar(_ t: String) {
    let l = "\(Date()) \(t)\n"
    if let h = FileHandle(forWritingAtPath: REGISTRO) { h.seekToEndOfFile(); h.write(l.data(using: .utf8)!); h.closeFile() }
    else { try? l.write(toFile: REGISTRO, atomically: true, encoding: .utf8) }
}

final class Delegado: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    var ventana: NSWindow!
    var web: WKWebView!
    var ruta = "/"
    var foto: String? = nil      // modo de comprobacion: guarda una imagen de la pantalla y sale
    var intentos = 0

    func applicationDidFinishLaunching(_ n: Notification) {
        let a = CommandLine.arguments
        if let i = a.firstIndex(of: "--prueba"), a.count > i + 2 { ruta = a[i + 1]; foto = a[i + 2] }
        let conf = WKWebViewConfiguration()   // la marca 'enapp' le dice a la pantalla que deje espacio para los botones de la ventana
        conf.userContentController.addUserScript(WKUserScript(source: "document.documentElement.classList.add('enapp')", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web = WKWebView(frame: .zero, configuration: conf)
        let fondo = NSColor(red: 0.051, green: 0.059, blue: 0.075, alpha: 1)
        web.underPageBackgroundColor = fondo
        web.navigationDelegate = self; web.uiDelegate = self; web.allowsBackForwardNavigationGestures = true
        ventana = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1060, height: 840), styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        ventana.title = "Voz de Tito"; ventana.isReleasedWhenClosed = false; ventana.minSize = NSSize(width: 520, height: 480)
        ventana.titlebarAppearsTransparent = true; ventana.titleVisibility = .hidden; ventana.appearance = NSAppearance(named: .darkAqua); ventana.backgroundColor = fondo
        ventana.contentView = web; ventana.center(); ventana.setFrameAutosaveName("VozDeTito")
        armarMenu()
        ventana.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true)
        cartel("Abriendo Voz de Tito…")
        encender()
        if foto == nil { Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { _ in self.vigilar() } }
    }

    func cartel(_ t: String) {
        web.loadHTMLString("<body style='margin:0;display:grid;place-items:center;height:100vh;background:#0d0f13;color:#98a1ac;font:17px -apple-system'><p>\(t)</p></body>", baseURL: nil)
    }

    func responde(_ sigue: @escaping (Bool) -> Void) {
        var p = URLRequest(url: URL(string: SITIO + "/lista")!); p.timeoutInterval = 5
        URLSession.shared.dataTask(with: p) { _, r, _ in
            let bien = (r as? HTTPURLResponse)?.statusCode == 200
            DispatchQueue.main.async { sigue(bien) }
        }.resume()
    }

    func encender() {
        responde { bien in
            if bien { self.abrir(self.ruta); return }
            self.intentos += 1
            if self.intentos == 1 { anotar("la aplicacion no respondia; se enciende"); self.arrancarServidor() }
            if self.intentos > 40 { self.cartel("No pude encender Voz de Tito. Cierra esta ventana y vuelve a abrirla."); anotar("no encendio"); return }
            DispatchQueue.main.asyncAfter(deadline: .now() + 1) { self.encender() }
        }
    }

    func arrancarServidor() {
        let t = Process(); t.executableURL = URL(fileURLWithPath: "/bin/zsh")
        // Con el servicio instalado se le pide a launchd que la encienda; sin el, se enciende como antes.
        t.arguments = ["-c", "P=\"$HOME/Library/LaunchAgents/\(SERVICIO).plist\"; if [ -f \"$P\" ]; then launchctl kickstart gui/$(id -u)/\(SERVICIO) 2>/dev/null || launchctl bootstrap gui/$(id -u) \"$P\"; else cd '\(BASE)' && (nohup .venv/bin/python app.py >> registros/app.log 2>&1 < /dev/null &); fi"]
        try? t.run()
    }

    // Vigia: si la aplicacion deja de responder tres revisiones seguidas (minuto y medio), se vuelve a encender sola.
    var caidas = 0
    func vigilar() {
        responde { bien in
            if bien { self.caidas = 0; return }
            self.caidas += 1
            if self.caidas >= 3 { anotar("la aplicacion dejo de responder; se vuelve a encender"); self.arrancarServidor(); self.caidas = 0 }
        }
    }

    func abrir(_ r: String) { web.load(URLRequest(url: URL(string: SITIO + r)!)) }
    @objc func irCrear() { abrir("/") }
    @objc func irLab() { abrir("/lab") }
    @objc func irGrabar() { abrir("/grabar") }
    @objc func irFab() { abrir("/fab") }
    @objc func recargar() { if web.url?.host == "127.0.0.1" { web.reload() } else { intentos = 0; encender() } }
    @objc func enNavegador() { NSWorkspace.shared.open(URL(string: SITIO + (web.url?.path ?? "/"))!) }
    @objc func mostrar() { ventana.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true) }

    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { false }
    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows v: Bool) -> Bool { mostrar(); return true }

    func armarMenu() {
        let m = NSMenu()
        func sub(_ titulo: String, _ items: [(String, Selector?, String, AnyObject?)]) {
            let mi = NSMenuItem(); let s = NSMenu(title: titulo)
            for (t, sel, k, obj) in items {
                if t == "-" { s.addItem(.separator()); continue }
                let i = NSMenuItem(title: t, action: sel, keyEquivalent: k); i.target = obj; s.addItem(i)
            }
            mi.submenu = s; m.addItem(mi)
        }
        sub("Voz de Tito", [("Ocultar Voz de Tito", #selector(NSApplication.hide(_:)), "h", nil), ("-", nil, "", nil), ("Salir de Voz de Tito", #selector(NSApplication.terminate(_:)), "q", nil)])
        sub("Edición", [("Deshacer", Selector(("undo:")), "z", nil), ("Rehacer", Selector(("redo:")), "Z", nil), ("-", nil, "", nil), ("Cortar", #selector(NSText.cut(_:)), "x", nil),
                        ("Copiar", #selector(NSText.copy(_:)), "c", nil), ("Pegar", #selector(NSText.paste(_:)), "v", nil), ("Seleccionar todo", #selector(NSText.selectAll(_:)), "a", nil)])
        sub("Ir", [("Crear audio", #selector(irCrear), "1", self), ("Laboratorio", #selector(irLab), "2", self), ("Grabar mi voz", #selector(irGrabar), "3", self), ("Fábrica", #selector(irFab), "4", self), ("-", nil, "", nil),
                   ("Recargar", #selector(recargar), "r", self), ("Abrir en el navegador", #selector(enNavegador), "", self)])
        sub("Ventana", [("Minimizar", #selector(NSWindow.performMiniaturize(_:)), "m", nil), ("Cerrar", #selector(NSWindow.performClose(_:)), "w", nil), ("-", nil, "", nil),
                        ("Mostrar Voz de Tito", #selector(mostrar), "0", self)])
        NSApp.mainMenu = m
    }

    // Navegacion: solo la aplicacion local se muestra aqui; cualquier otro enlace va al navegador.
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler d: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = a.request.url else { d(.cancel); return }
        if u.scheme == "about" || u.host == "127.0.0.1" { d(a.shouldPerformDownload ? .download : .allow); return }
        if u.scheme == "http" || u.scheme == "https" { NSWorkspace.shared.open(u) }
        d(.cancel)
    }
    func webView(_ w: WKWebView, decidePolicyFor r: WKNavigationResponse, decisionHandler d: @escaping (WKNavigationResponsePolicy) -> Void) { d(r.canShowMIMEType ? .allow : .download) }
    func webView(_ w: WKWebView, navigationAction: WKNavigationAction, didBecome dl: WKDownload) { dl.delegate = self }
    func webView(_ w: WKWebView, navigationResponse: WKNavigationResponse, didBecome dl: WKDownload) { dl.delegate = self }
    func download(_ dl: WKDownload, decideDestinationUsing r: URLResponse, suggestedFilename n: String, completionHandler c: @escaping (URL?) -> Void) {
        let d = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask)[0]; var u = d.appendingPathComponent(n); var k = 2
        while FileManager.default.fileExists(atPath: u.path) { u = d.appendingPathComponent("\(k) \(n)"); k += 1 }
        c(u)
    }
    func webView(_ w: WKWebView, didFinish nav: WKNavigation!) {
        guard w.url?.host == "127.0.0.1" else { return }
        anotar("cargo \(w.url?.path ?? "")"); fallos = 0
        if let f = foto { DispatchQueue.main.asyncAfter(deadline: .now() + 2.5) { self.retratar(f) } }
    }
    var fallos = 0
    func webView(_ w: WKWebView, didFailProvisionalNavigation nav: WKNavigation!, withError e: Error) {
        anotar("fallo al cargar: \(e.localizedDescription)"); fallos += 1
        if fallos > 5 { cartel("No pude mostrar Voz de Tito. Usa el menú Ir, Recargar."); return }
        intentos = 0; DispatchQueue.main.asyncAfter(deadline: .now() + 1) { self.encender() }
    }
    func webViewWebContentProcessDidTerminate(_ w: WKWebView) { anotar("la pantalla se reinicio"); w.reload() }

    // Ventanas que la pantalla necesita: avisos, confirmaciones, elegir archivo y microfono.
    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url { if u.host == "127.0.0.1" { w.load(a.request) } else { NSWorkspace.shared.open(u) } }
        return nil
    }
    func webView(_ w: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler c: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = m; a.addButton(withTitle: "Aceptar"); a.beginSheetModal(for: ventana) { _ in c() }
    }
    func webView(_ w: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler c: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = m; a.addButton(withTitle: "Aceptar"); a.addButton(withTitle: "Cancelar"); a.beginSheetModal(for: ventana) { r in c(r == .alertFirstButtonReturn) }
    }
    func webView(_ w: WKWebView, runJavaScriptTextInputPanelWithPrompt p: String, defaultText t: String?, initiatedByFrame f: WKFrameInfo, completionHandler c: @escaping (String?) -> Void) {
        let a = NSAlert(); a.messageText = p; let campo = NSTextField(frame: NSRect(x: 0, y: 0, width: 320, height: 24)); campo.stringValue = t ?? ""; a.accessoryView = campo
        a.addButton(withTitle: "Aceptar"); a.addButton(withTitle: "Cancelar"); a.beginSheetModal(for: ventana) { r in c(r == .alertFirstButtonReturn ? campo.stringValue : nil) }
    }
    func webView(_ w: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo, completionHandler c: @escaping ([URL]?) -> Void) {
        let o = NSOpenPanel(); o.allowsMultipleSelection = p.allowsMultipleSelection; o.canChooseDirectories = false
        o.beginSheetModal(for: ventana) { r in c(r == .OK ? o.urls : nil) }
    }
    func webView(_ w: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type: WKMediaCaptureType, decisionHandler d: @escaping (WKPermissionDecision) -> Void) {
        d(o.host == "127.0.0.1" ? .grant : .deny)
    }

    // Comprobacion sin tocar nada: anota lo que hay en pantalla, guarda una imagen y cierra.
    func retratar(_ f: String) {
        let js = "JSON.stringify({titulo:document.title,botones:document.querySelectorAll('button').length,puntos:document.querySelectorAll('.pt').length,micro:!!(navigator.mediaDevices&&navigator.mediaDevices.getUserMedia),audio:typeof Audio})"
        web.evaluateJavaScript(js) { r, _ in
            anotar("comprobacion \(r ?? "sin respuesta")")
            self.web.takeSnapshot(with: WKSnapshotConfiguration()) { img, _ in
                if let t = img?.tiffRepresentation, let b = NSBitmapImageRep(data: t)?.representation(using: .png, properties: [:]) { try? b.write(to: URL(fileURLWithPath: f)); anotar("imagen \(f)") }
                NSApp.terminate(nil)
            }
        }
    }
}

let app = NSApplication.shared
let delegado = Delegado()
app.delegate = delegado
app.setActivationPolicy(.regular)
app.run()
