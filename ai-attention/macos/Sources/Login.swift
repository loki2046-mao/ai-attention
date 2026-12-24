import AppKit
import ServiceManagement
import CoreServices

// Older login items (including ones added in System Settings) can be listed by
// exact URL even when ServiceManagement cannot resolve a locally signed app.
// Read-only unless a user specifically removes our own matching item. Never
// insert an item via this deprecated API or evade a system approval request.
private struct UserLoginList {
    let list: LSSharedFileList
    let ours: [LSSharedFileListItem]
    init?() {
        guard Bundle.main.bundleURL.pathExtension == "app",
              let source = LSSharedFileListCreate(nil, kLSSharedFileListSessionLoginItems.takeUnretainedValue(), nil)?.takeRetainedValue(),
              let entries = LSSharedFileListCopySnapshot(source, nil)?.takeRetainedValue() as? [LSSharedFileListItem] else { return nil }
        let target = Bundle.main.bundleURL.standardizedFileURL.resolvingSymlinksInPath().path
        let options = UInt32(kLSSharedFileListNoUserInteraction | kLSSharedFileListDoNotMountVolumes)
        list = source
        ours = entries.filter { entry in
            var u: Unmanaged<CFURL>?
            guard LSSharedFileListItemResolve(entry, options, &u, nil) == noErr,
                  let resolved = u?.takeRetainedValue() as URL?, resolved.isFileURL else { return false }
            return resolved.standardizedFileURL.resolvingSymlinksInPath().path == target
        }
    }
    func removeOwnEntries() throws {
        for entry in ours {
            let code = LSSharedFileListItemRemove(list, entry)
            if code != noErr { throw NSError(domain:NSOSStatusErrorDomain,code:Int(code)) }
        }
    }
}
import SwiftUI

// The menu and the CLI share the same system registration. Never persist an "enabled" flag.
enum LoginItem {
    typealias Status = SMAppService.Status
    static func combined(_ service: Status, matching: Int?) -> Status {
        // Never obscure a blocked or pending registration.
        guard service == .notFound || service == .notRegistered else { return service }
        guard let count = matching, count > 0 else { return service }
        return .enabled
    }
    static var status: Status {
        let native = SMAppService.mainApp.status
        if native == .notFound || native == .notRegistered {
            return combined(native, matching:UserLoginList()?.ours.count)
        }
        return native
    }

    static func label(_ state: Status) -> String {
        switch state {
        case .enabled: return "enabled"
        case .notRegistered: return "notRegistered"
        case .requiresApproval: return "requiresApproval"
        case .notFound: return "notFound"
        @unknown default: return "unknown"
        }
    }

    struct Result {
        let state: Status
        let error: NSError?
        func matches(_ enabled: Bool) -> Bool {
            state == (enabled ? .enabled : .notRegistered)
        }
    }

    static func setEnabled(_ enabled: Bool) -> Result {
        let service = SMAppService.mainApp
        let before = status
        var failure: NSError?
        do {
            if enabled {
                // A revoked or pending approval belongs to the user in System Settings.
                if before != .enabled && before != .requiresApproval {
                    try service.register()
                }
            } else if before == .enabled || before == .requiresApproval {
                try service.unregister()
            }
        } catch {
            failure = error as NSError
        }
        if !enabled && before == .enabled &&
           (service.status == .notFound || service.status == .notRegistered),
           let legacy = UserLoginList(), !legacy.ours.isEmpty {
            do {
                try legacy.removeOwnEntries()
                failure = nil
            } catch {
                failure = error as NSError
            }
        }
        let after = status
        if !enabled && after == .notFound, let entries = UserLoginList(), entries.ours.isEmpty {
            return Result(state:.notRegistered,error:nil)
        }
        let verified = enabled ? after == .enabled : after == .notRegistered
        return Result(state: after, error: verified ? nil : failure)
    }

    // Run before NSApplication.shared. Never start the panel or open System Settings from a CLI check.
    static func processCommand() {
        let args = CommandLine.arguments.dropFirst()
        guard args.contains(where: { $0.hasPrefix("--login") || $0.hasSuffix("-login") }) else { return }
        guard args.count == 1, let command = args.first,
              ["--enable-login", "--disable-login", "--login-status"].contains(command),
              Bundle.main.bundleURL.pathExtension == "app" else {
            fputs("请直接运行余量.app/Contents/MacOS/YuLiangTray，指定 --login-status、--enable-login 或 --disable-login。\n", stderr)
            exit(64)
        }
        let reading = command == "--login-status"
        let desired = command == "--enable-login"
        let result = reading ? Result(state: status, error: nil) : setEnabled(desired)
        print(label(result.state))
        if let error = result.error {
            fputs("macOS 登录项返回 \(error.domain) \(error.code)。\n", stderr)
        }
        if result.state == .requiresApproval {
            fputs("请在「系统设置 → 通用 → 登录项与扩展」允许余量登录时打开。\n", stderr)
        }
        if !reading && !result.matches(desired) {
            if result.state == .requiresApproval { exit(2) }
            fputs("系统未确认更改。请检查应用位置、签名与系统登录项。\n", stderr)
            exit(1)
        }
        exit(0)
    }
}

// Lives only as long as the popover. Re-read on every presentation and when System Settings changes.
final class LoginControl: ObservableObject {
    @Published private(set) var state = LoginItem.status
    @Published private(set) var pending = false
    @Published private(set) var failed = false

    func refresh() {
        guard !pending else { return }
        let current = LoginItem.status
        if current != state {
            state = current
            failed = false
        }
    }

    private func request(_ enabled: Bool, tray: Tray) {
        guard !pending else { return }
        pending = true
        DispatchQueue.global(qos: .userInitiated).async {
            let result = LoginItem.setEnabled(enabled)
            DispatchQueue.main.async {
                self.pending = false
                self.state = result.state
                self.failed = !result.matches(enabled)
                if !self.failed {
                    tray.notice(enabled ? "已开启登录时打开" : "已关闭登录时打开")
                } else if result.state == .requiresApproval {
                    tray.notice("请在更多里打开系统登录项确认")
                } else {
                    tray.notice("未能更改，请检查系统登录项")
                }
            }
        }
    }

    @ViewBuilder func actions(_ tray: Tray) -> some View {
        if state == .requiresApproval {
            Button("登录时打开 · 前往系统批准…") { SMAppService.openSystemSettingsLoginItems() }
            Button("取消登录时打开请求") { self.request(false, tray: tray) }.disabled(pending)
        } else {
            Toggle("登录时打开", isOn: Binding(
                get: { self.state == .enabled },
                set: { self.request($0, tray: tray) }
            )).disabled(pending)
            if failed || state == .notFound {
                Button("查看系统登录项…") { SMAppService.openSystemSettingsLoginItems() }
            }
        }
    }
}
