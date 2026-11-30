import Foundation
import NaturalLanguage
while let line = readLine() {
    let data = line.data(using: .utf8)!
    let request = try JSONSerialization.jsonObject(with: data) as! [String: String]
    let text = request["text"]!
    let tokenizer = NLTokenizer(unit: .word)
    tokenizer.string = text
    tokenizer.setLanguage(.simplifiedChinese)
    var tokens: [String] = []
    tokenizer.enumerateTokens(in: text.startIndex..<text.endIndex) { range, _ in
        tokens.append(String(text[range]))
        return true
    }
    let result = try JSONSerialization.data(withJSONObject: tokens)
    print(String(data: result, encoding: .utf8)!)
    fflush(stdout)
}
