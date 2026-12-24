import AppKit

// Installer utility. No status item, preferences, HTTP or account access during a build.
if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--export-icon" {
    do {
        try Brand.exportIcon(to: URL(fileURLWithPath: CommandLine.arguments[2]))
    } catch {
        fputs("无法生成应用图标。\n", stderr)
        exit(1)
    }
    exit(0)
}

LoginItem.processCommand()
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let tray = Tray()
app.delegate = tray
app.run()
