import AppKit

// Read the application-facing replacement service without opening a window.
let expectedData = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
let expected = try JSONSerialization.jsonObject(with: expectedData) as! [[String: Any]]
let live = NSSpellChecker.shared.userReplacementsDictionary
let matched = expected.filter { row in
    guard let code = row["replace"] as? String, let phrase = row["with"] as? String else { return false }
    return live[code] == phrase
}.count
let result: [String: Any] = ["expected": expected.count, "matched": matched,
                             "service_total": live.count, "opens_window": false]
let output = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys])
print(String(data: output, encoding: .utf8)!)
exit(matched == expected.count ? 0 : 1)
