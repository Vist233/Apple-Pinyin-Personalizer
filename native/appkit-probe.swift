import AppKit
import Carbon
import Darwin

func currentSourceID() -> String {
    let source = TISCopyCurrentKeyboardInputSource().takeRetainedValue()
    let pointer = TISGetInputSourceProperty(source, kTISPropertyInputSourceID)!
    return Unmanaged<CFString>.fromOpaque(pointer).takeUnretainedValue() as String
}
if CommandLine.arguments.count == 2 && CommandLine.arguments[1] == "--capture-context" {
    let value: [String: Any] = ["pid": NSWorkspace.shared.frontmostApplication?.processIdentifier ?? 0,
                               "input_source": currentSourceID()]
    let data = try! JSONSerialization.data(withJSONObject: value)
    print(String(data: data, encoding: .utf8)!)
    exit(0)
}
guard CommandLine.arguments.count == 6 else {
    fputs("Launch this probe through the appkit-probe CLI command.\n", stderr)
    exit(2)
}
let pinyin = CommandLine.arguments[1]
let expected = CommandLine.arguments[2]
let resultPath = CommandLine.arguments[3]
try! String(getpid()).write(toFile: resultPath + ".pid", atomically: true, encoding: .utf8)
let previousPID = Int32(CommandLine.arguments[4]) ?? 0
let previousSourceID = CommandLine.arguments[5]

final class ProbeTextView: NSTextView {
    override func cancelOperation(_ sender: Any?) {
        inputContext?.discardMarkedText()
        unmarkText()
    }
}

final class ProbeDelegate: NSObject, NSApplicationDelegate {
    let previousApp = NSRunningApplication(processIdentifier: previousPID)
    var window: NSWindow!
    var view: ProbeTextView!

    func pump(_ seconds: Double) {
        let deadline = Date(timeIntervalSinceNow: seconds)
        while Date() < deadline {
            if let event = NSApp.nextEvent(matching: .any, until: deadline, inMode: .default, dequeue: true) {
                NSApp.sendEvent(event)
            }
        }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        window = NSWindow(contentRect: NSRect(x: 100, y: 100, width: 500, height: 180),
                          styleMask: [.titled], backing: .buffered, defer: false)
        window.title = "Native Pinyin verification"
        view = ProbeTextView(frame: NSRect(x: 0, y: 0, width: 500, height: 180))
        window.contentView = view
        window.makeKeyAndOrderFront(nil)
        window.makeFirstResponder(view)
        NSApp.activate(ignoringOtherApps: true)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { self.verify() }
    }

    func key(_ code: UInt16) {
        let physical = CGEvent(keyboardEventSource: nil, virtualKey: code, keyDown: true)!
        physical.flags = .maskNonCoalesced
        view.keyDown(with: NSEvent(cgEvent: physical)!)
        pump(0.1)
    }

    func finish(_ result: [String: Any]) -> Never {
        view.inputContext?.discardMarkedText()
        view.inputContext?.deactivate()
        let filter = [kTISPropertyInputSourceID as String: previousSourceID] as CFDictionary
        let sources = TISCreateInputSourceList(filter, false).takeRetainedValue() as! [TISInputSource]
        if let source = sources.first { TISSelectInputSource(source) }
        window.orderOut(nil)
        previousApp?.activate(options: [])
        let data = try! JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
        try! data.write(to: URL(fileURLWithPath: resultPath), options: .atomic)
        print(String(data: data, encoding: .utf8)!)
        fflush(stdout)
        exit(result["success"] as? Bool == true ? 0 : 1)
    }

    func verify() {
        window.makeKeyAndOrderFront(nil)
        window.makeFirstResponder(view)
        NSApp.activate(ignoringOtherApps: true)
        pump(0.3)
        guard NSApp.isActive && window.isKeyWindow else {
            finish(["success": false, "reason": "test_window_not_active"])
        }
        let context = view.inputContext!
        context.selectedKeyboardInputSource = "com.apple.inputmethod.SCIM.ITABC"
        let filter = [kTISPropertyInputSourceID as String: "com.apple.inputmethod.SCIM.ITABC"] as CFDictionary
        let sources = TISCreateInputSourceList(filter, false).takeRetainedValue() as! [TISInputSource]
        guard let source = sources.first, TISSelectInputSource(source) == noErr else {
            finish(["success": false, "reason": "pinyin_source_not_available"])
        }
        context.activate()
        pump(0.3)
        key(53)
        context.discardMarkedText()
        view.string = ""
        view.setSelectedRange(NSRange(location: 0, length: 0))
        context.activate()
        let keys: [Character: UInt16] = ["a":0,"s":1,"d":2,"f":3,"h":4,"g":5,"z":6,"x":7,"c":8,"v":9,"b":11,"q":12,"w":13,"e":14,"r":15,"y":16,"t":17,"o":31,"u":32,"i":34,"p":35,"l":37,"j":38,"k":40,"n":45,"m":46,"'":39]
        var marked = false
        for character in pinyin {
            guard let code = keys[character] else {
                finish(["success": false, "reason": "invalid_pinyin"])
            }
            guard NSApp.isActive && window.isKeyWindow else {
                finish(["success": false, "reason": "focus_changed"])
            }
            key(code)
            marked = marked || view.hasMarkedText()
        }
        key(49)
        let actual = view.string
        finish(["success": marked && actual == expected,
                "marked_composition_observed": marked, "actual": actual, "expected": expected])
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = ProbeDelegate()
app.delegate = delegate
app.run()
