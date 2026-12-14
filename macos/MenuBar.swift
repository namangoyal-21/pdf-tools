// Menu bar host for PDF Tools. It owns the lifecycle of the bundled Python server:
// start on launch, stop on quit, and quit itself if the server exits.
import AppKit
import ServiceManagement

// Must match PORT in src/server.py.
let page = URL(string: "http://127.0.0.1:8790")!
let logPath = NSString(string: "~/Library/Logs/pdf-tools.log").expandingTildeInPath

final class AppDelegate: NSObject, NSApplicationDelegate, NSMenuDelegate {
    private var statusItem: NSStatusItem!
    private let server = Process()
    private let loginItem = NSMenuItem(title: "Open at Login", action: #selector(toggleLogin), keyEquivalent: "")
    private var launchedAtLogin = false

    // MARK: - App lifecycle

    // The launch event is only readable here, while it is being handled.
    func applicationWillFinishLaunching(_ notification: Notification) {
        let event = NSAppleEventManager.shared().currentAppleEvent
        launchedAtLogin = event?.paramDescriptor(forKeyword: keyAEPropData)?.enumCodeValue == keyAELaunchedAsLogInItem
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        statusItem.button?.image = NSImage(systemSymbolName: "doc.on.doc", accessibilityDescription: "PDF Tools")
        let menu = NSMenu()
        menu.addItem(withTitle: "Open PDF Tools", action: #selector(openPage), keyEquivalent: "o").target = self
        loginItem.target = self
        menu.addItem(loginItem)
        menu.delegate = self
        menu.addItem(.separator())
        menu.addItem(withTitle: "Quit PDF Tools", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        statusItem.menu = menu
        enableLoginOnFirstRun()
        stopLeftoverServer()
        startServer()
    }

    // MARK: - Open at login

    // Only once, so that turning it off later stays off.
    private func enableLoginOnFirstRun() {
        if UserDefaults.standard.bool(forKey: "loginItemSet") { return }
        do {
            try SMAppService.mainApp.register()
            UserDefaults.standard.set(true, forKey: "loginItemSet")
        } catch {
            NSLog("Open at login failed: \(error)")
        }
    }

    func menuWillOpen(_ menu: NSMenu) {
        loginItem.state = SMAppService.mainApp.status == .enabled ? .on : .off
    }

    @objc private func toggleLogin() {
        let service = SMAppService.mainApp
        do {
            if service.status == .enabled {
                try service.unregister()
            } else {
                try service.register()
            }
        } catch {
            // Switched off in System Settings: only the user can switch it back on there.
            SMAppService.openSystemSettingsLoginItems()
        }
    }

    // MARK: - Server process

    // A server left behind by a crash or force quit would keep the port busy.
    private func stopLeftoverServer() {
        var request = URLRequest(url: page.appendingPathComponent("quit"), timeoutInterval: 2)
        request.httpMethod = "POST"
        request.setValue("application/pdf", forHTTPHeaderField: "Content-Type")
        let done = DispatchSemaphore(value: 0)
        var stopped = false
        URLSession.shared.dataTask(with: request) { _, response, _ in
            stopped = (response as? HTTPURLResponse)?.statusCode == 200
            done.signal()
        }.resume()
        done.wait()
        if stopped { Thread.sleep(forTimeInterval: 1) }
    }

    // server.py opens the page once it is listening, except at login.
    private func startServer() {
        FileManager.default.createFile(atPath: logPath, contents: nil)
        let log = FileHandle(forWritingAtPath: logPath)
        // /usr/bin/python3 comes with Apple's Command Line Tools.
        server.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        server.arguments = [Bundle.main.path(forResource: "server", ofType: "py")!]
            + (launchedAtLogin ? ["--no-open"] : [])
        // 1 means enabled (SMAppService.Status).
        log?.write("Open at login status: \(SMAppService.mainApp.status.rawValue)\n".data(using: .utf8)!)
        server.standardOutput = log
        server.standardError = log
        // Also covers the "Quit PDF Tools" button on the page: the app leaves with the server.
        server.terminationHandler = { process in
            DispatchQueue.main.async {
                if process.terminationReason == .exit && process.terminationStatus != 0 { self.fail() }
                NSApp.terminate(nil)
            }
        }
        do { try server.run() } catch { fail(); NSApp.terminate(nil) }
    }

    private func fail() {
        NSApp.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = "PDF Tools did not start"
        alert.informativeText = "See \(logPath)"
        alert.runModal()
    }

    // MARK: - Actions

    @objc private func openPage() { NSWorkspace.shared.open(page) }

    // Double-clicking the app while it is already running.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        openPage()
        return false
    }

    func applicationWillTerminate(_ notification: Notification) {
        if server.isRunning { server.terminate() }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
