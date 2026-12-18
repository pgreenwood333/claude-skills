// Exports SF Symbols as white-on-transparent PNGs for the store-screenshot renderer.
// Usage: xcrun swift export_symbols.swift <out dir> <name> [<name> ...]
import AppKit

let args = CommandLine.arguments
guard args.count >= 3 else {
  print("Usage: xcrun swift export_symbols.swift <out dir> <symbol name> [<symbol name> ...]")
  exit(1)
}
let outDir = args[1]
try! FileManager.default.createDirectory(atPath: outDir, withIntermediateDirectories: true)
for name in args.dropFirst(2) {
  let config = NSImage.SymbolConfiguration(pointSize: 240, weight: .semibold)
  guard let base = NSImage(systemSymbolName: name, accessibilityDescription: nil)?.withSymbolConfiguration(config) else {
    print("missing \(name)")
    continue
  }
  let size = base.size
  let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(size.width * 2), pixelsHigh: Int(size.height * 2),
                             bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                             colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  rep.size = size
  NSGraphicsContext.saveGraphicsState()
  NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
  let rect = NSRect(origin: .zero, size: size)
  base.draw(in: rect)
  NSColor.white.set()
  rect.fill(using: .sourceAtop)
  NSGraphicsContext.restoreGraphicsState()
  let url = URL(fileURLWithPath: outDir).appendingPathComponent(name + ".png")
  try! rep.representation(using: .png, properties: [:])!.write(to: url)
  print("wrote \(name) \(Int(size.width * 2))x\(Int(size.height * 2))")
}
