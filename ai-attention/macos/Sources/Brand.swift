import AppKit

enum Brand {
    static let name = Bundle.main.object(forInfoDictionaryKey: "TrayName") as? String ?? "余量"
    static let hideQuota = (Bundle.main.object(forInfoDictionaryKey: "TrayHideQuota") as? Bool) ?? false
    static let accent: NSColor = {
        let hex = Bundle.main.object(forInfoDictionaryKey: "TrayAccent") as? String ?? "087C6A"
        let rgb = UInt32(hex, radix: 16) ?? 0x087C6A
        return NSColor(srgbRed: CGFloat(rgb >> 16) / 255, green: CGFloat(rgb >> 8 & 255) / 255,
                       blue: CGFloat(rgb & 255) / 255, alpha: 1)
    }()

    // Preserve the hue, adjust lightness for legibility on the two panel backgrounds.
    static func ink(dark: Bool) -> NSColor {
        var color = accent
        for _ in 0..<12 {
            let luma = color.redComponent * 0.21 + color.greenComponent * 0.72 + color.blueComponent * 0.07
            if dark ? luma > 0.73 : luma < 0.45 { break }
            color = color.blended(withFraction: 0.16, of: dark ? .white : .black)?.usingColorSpace(.sRGB) ?? color
        }
        return color
    }

    // A small headset, drawn locally. No logos, portraits, fonts or downloaded art.
    static func badge(_ size: CGFloat, waiting: Bool = false, quiet: Bool = false, tile: Bool = false) -> NSImage {
        let image = NSImage(size: NSSize(width: size, height: size), flipped: false) { bounds in
            NSGraphicsContext.saveGraphicsState()
            defer { NSGraphicsContext.restoreGraphicsState() }
            let transform = NSAffineTransform()
            transform.scale(by: bounds.width / 100)
            transform.concat()
            let navy = NSColor(srgbRed: 0.055, green: 0.115, blue: 0.18, alpha: 1)
            let tint = quiet ? NSColor(srgbRed: 0.42, green: 0.35, blue: 0.87, alpha: 1) : accent
            let bright = tint.blended(withFraction: 0.50, of: .white) ?? tint
            func rounded(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ r: CGFloat) -> NSBezierPath {
                NSBezierPath(roundedRect: NSRect(x: x, y: y, width: w, height: h), xRadius: r, yRadius: r)
            }
            func fill(_ path: NSBezierPath, _ color: NSColor) {
                color.setFill()
                path.fill()
            }
            func stroke(_ path: NSBezierPath, _ color: NSColor, _ width: CGFloat) {
                color.setStroke()
                path.lineWidth = width
                path.lineCapStyle = .round
                path.stroke()
            }
            if tile {
                NSGradient(starting: tint, ending: navy)?.draw(in: rounded(5, 5, 90, 90, 21), angle: -75)
                let inset = NSAffineTransform()
                inset.translateX(by: 11, yBy: 11)
                inset.scale(by: 0.78)
                inset.concat()
            }
            let band = NSBezierPath()
            band.appendArc(withCenter: NSPoint(x: 50, y: 48), radius: 37, startAngle: 0, endAngle: 180)
            stroke(band, .white, 12)
            stroke(band, navy, 7)
            let shell = rounded(11, 11, 78, 64, 25)
            fill(shell, .white)
            stroke(shell, navy, 3)
            let screen = rounded(18, 21, 64, 45, 19)
            fill(screen, navy)
            for x: CGFloat in [36, 64] {
                if quiet {
                    fill(rounded(x - 8, 40, 16, 5, 2.5), bright)
                } else {
                    fill(rounded(x - 5, 35, 10, 19, 5), bright)
                }
            }
            for x: CGFloat in [4, 83] {
                let earpiece = rounded(x, 26, 13, 31, 6.5)
                stroke(earpiece, .white, 5)
                fill(earpiece, tint)
            }
            if waiting || quiet {
                let dot = NSBezierPath(ovalIn: NSRect(x: 68, y: 4, width: 28, height: 28))
                stroke(dot, .white, 7)
                fill(dot, quiet ? tint : .systemRed)
            }
            return true
        }
        image.isTemplate = false
        image.accessibilityDescription = name
        return image
    }

    // Modern ICNS is a series of PNG chunks with big-endian sizes, including each header.
    static func exportIcon(to url: URL) throws {
        func chunk(_ tag: String, _ payload: Data) -> Data {
            var size = UInt32(payload.count + 8).bigEndian
            return Data(tag.utf8) + withUnsafeBytes(of: &size) { Data($0) } + payload
        }
        let types = [(16, "icp4"), (32, "icp5"), (64, "icp6"), (128, "ic07"),
                     (256, "ic08"), (512, "ic09"), (1024, "ic10")]
        var icons = Data()
        for (pixels, tag) in types {
            guard let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels,
                bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                bytesPerRow: 0, bitsPerPixel: 0), let context = NSGraphicsContext(bitmapImageRep: bitmap)
            else { throw CocoaError(.fileWriteUnknown) }
            NSGraphicsContext.saveGraphicsState()
            NSGraphicsContext.current = context
            let size = CGFloat(pixels)
            badge(size, tile: true).draw(in: NSRect(x: 0, y: 0, width: size, height: size))
            NSGraphicsContext.restoreGraphicsState()
            guard let data = bitmap.representation(using: .png, properties: [:]) else { throw CocoaError(.fileWriteUnknown) }
            icons += chunk(tag, data)
        }
        try chunk("icns", icons).write(to: url, options: .withoutOverwriting)
    }
}
