// Dibuja el icono de Voz de Tito (fondo oscuro, ondas doradas) en el PNG que se le indique.
import Cocoa
let n = 1024
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: n, pixelsHigh: n, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
NSColor(red: 0.078, green: 0.094, blue: 0.114, alpha: 1).setFill()
NSBezierPath(roundedRect: NSRect(x: 100, y: 100, width: 824, height: 824), xRadius: 185, yRadius: 185).fill()
NSColor(red: 0.91, green: 0.72, blue: 0.29, alpha: 1).setFill()
let altos: [CGFloat] = [150, 300, 470, 250, 380, 190, 110]
for (i, h) in altos.enumerated() {
    NSBezierPath(roundedRect: NSRect(x: 232 + CGFloat(i) * 84, y: 512 - h / 2, width: 52, height: h), xRadius: 26, yRadius: 26).fill()
}
NSGraphicsContext.current?.flushGraphics()
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
