import AppKit

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let window = NSWindow(contentRect: NSRect(x:0,y:0,width:550,height:560),
                      styleMask:[.titled,.closable],backing:.buffered,defer:false)
window.title = "Swack Tools"
window.isReleasedWhenClosed = false
window.center()
let panel = window.contentView!
panel.wantsLayer = true
if CommandLine.arguments.contains("--snapshot") {
    window.appearance = NSAppearance(named:.aqua)
    panel.layer?.backgroundColor = NSColor(white:0.96,alpha:1).cgColor
}
func place(_ view:NSView,_ x:Int,_ y:Int,_ width:Int,_ height:Int) {
    view.frame = NSRect(x:x,y:y,width:width,height:height)
    panel.addSubview(view)
}
func label(_ text:String,_ y:Int,_ size:CGFloat = 14) {
    let field = NSTextField(labelWithString:text)
    field.font = .systemFont(ofSize:size,weight:size > 16 ? .bold : .regular)
    place(field,32,y,490,Int(size)+9)
}
label("Install AIO CRW",500,26)
label("Choose one or more apps. Quit Claude Desktop before installing.",467)
let checks = ["Antigravity","Claude Desktop","ChatGPT Desktop (Codex)",
              "Add the Swack Tools marketplace where supported"].enumerated().map { i,title in
    let button = NSButton(checkboxWithTitle:title,target:nil,action:nil)
    button.state = .on
    place(button,32,425-i*33,490,25)
    return button
}
label("CRW server",282,17)
let endpoint = NSTextField()
endpoint.placeholderString = "https://crw.example.com"
place(endpoint,32,245,486,29)
label("Leave blank to download and start the Docker stack (about 10 GB).",211)
let apiKey = NSSecureTextField()
apiKey.placeholderString = "API key (optional; hidden)"
place(apiKey,32,169,486,29)
label("Requires Node.js 22+ and the command-line tools for your apps.",123)
let status = NSTextField(wrappingLabelWithString:"")
place(status,32,17,360,85)
let install = NSButton(title:"Install",target:nil,action:nil)
install.bezelStyle = .rounded
install.keyEquivalent = "\r"
place(install,401,26,120,35)
class Controller:NSObject,NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool { true }
    @objc func start() {
        let task = Process()
        let log = Pipe()
        var args = (0..<3).filter{ checks[$0].state == .on }.map{"--app=\($0)"}
        if args.isEmpty { status.stringValue = "Select an app first."; return }
        if checks[3].state == .off { args.append("--no-marketplace") }
        args.append("--endpoint="+endpoint.stringValue)
        let home = NSHomeDirectory()
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:\(home)/.local/bin:\(home)/.docker/bin:/usr/bin:/bin"
        env["CRW_SETUP_API_KEY"] = apiKey.stringValue
        task.environment = env
        task.executableURL = URL(fileURLWithPath:"/usr/bin/env")
        task.arguments = ["node",Bundle.main.resourcePath!+"/setup/setup.cjs"] + args
        task.standardOutput = log
        task.standardError = log
        install.isEnabled = false
        status.stringValue = "Installing…"
        DispatchQueue.global().async {
            var result = ""
            do {
                try task.run()
                let data = log.fileHandleForReading.readDataToEndOfFile()
                task.waitUntilExit()
                result = String(decoding:data,as:UTF8.self)
                if task.terminationStatus != 0 { result = "Setup needs attention.\n" + result }
            } catch { result = error.localizedDescription }
            let message = result
            DispatchQueue.main.async {
                install.isEnabled = true
                let alert = NSAlert()
                alert.messageText = "AIO CRW"
                alert.informativeText = String(message.suffix(900))
                alert.runModal()
                status.stringValue = ""
            }
        }
    }
}
let controller = Controller()
app.delegate = controller
install.target = controller
install.action = #selector(Controller.start)
window.makeKeyAndOrderFront(nil)
if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--snapshot" {
    panel.display()
    let bitmap = panel.bitmapImageRepForCachingDisplay(in:panel.bounds)!
    panel.cacheDisplay(in:panel.bounds,to:bitmap)
    try bitmap.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:CommandLine.arguments[2]))
} else {
    app.activate(ignoringOtherApps:true)
    app.run()
}
