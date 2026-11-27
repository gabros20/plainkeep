// Apple Vision OCR (macOS 15+ Swift API `RecognizeTextRequest`; the same framework ships on iOS 18+).
// usage: ocr_vision <image> [lang,lang]   -> JSON {lines:[{text,conf,box:[x,y,w,h]}], text, langs, supported, revision}
import Foundation
import Vision

let args = CommandLine.arguments
guard args.count >= 2 else { FileHandle.standardError.write("usage: ocr_vision <image> [langs]\n".data(using: .utf8)!); exit(2) }
let langs = (args.count > 2 ? args[2] : "en-US,hu-HU").split(separator: ",").map { String($0) }
var req = RecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = true
req.automaticallyDetectsLanguage = false
req.recognitionLanguages = langs.map { Locale.Language(identifier: $0) }
let supported = req.supportedRecognitionLanguages.map { $0.maximalIdentifier }
do {
    let obs = try await req.perform(on: URL(fileURLWithPath: args[1]))
    var lines: [[String: Any]] = []
    for o in obs {
        guard let c = o.topCandidates(1).first else { continue }
        let b = o.boundingBox
        lines.append(["text": c.string, "conf": Double(c.confidence), "box": [Double(b.origin.x), Double(b.origin.y), Double(b.width), Double(b.height)]])
    }
    let text = lines.map { $0["text"] as! String }.joined(separator: "\n")
    let out: [String: Any] = ["lines": lines, "text": text, "langs": langs, "supported": supported, "revision": "\(req.revision)"]
    let d = try JSONSerialization.data(withJSONObject: out, options: [.sortedKeys])
    FileHandle.standardOutput.write(d)
} catch { FileHandle.standardError.write("error: \(error)\n".data(using: .utf8)!); exit(1) }
