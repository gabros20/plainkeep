// Apple on-device speech: macOS 26 SpeechAnalyzer + SpeechTranscriber (same API on iOS 26), file input.
// usage: stt_apple <audio> [locale]   -> JSON {text, segments:[{start,end,text}], locale, installed}
import Foundation
import Speech
import AVFoundation

let args = CommandLine.arguments
guard args.count >= 2 else { exit(2) }
let loc = Locale(identifier: args.count > 2 ? args[2] : "en_US")
func fail(_ s: String) -> Never { FileHandle.standardError.write((s + "\n").data(using: .utf8)!); exit(1) }
let supported = await SpeechTranscriber.supportedLocales.map { $0.identifier }
guard supported.contains(where: { $0.replacingOccurrences(of: "-", with: "_") == loc.identifier.replacingOccurrences(of: "-", with: "_") }) else {
    fail("locale \(loc.identifier) not supported by SpeechTranscriber; supported hu? \(supported.filter { $0.hasPrefix("hu") })")
}
let tr = SpeechTranscriber(locale: loc, transcriptionOptions: [], reportingOptions: [], attributeOptions: [.audioTimeRange, .transcriptionConfidence])
let installed = await SpeechTranscriber.installedLocales.map { $0.identifier }
if let req = try await AssetInventory.assetInstallationRequest(supporting: [tr]) { try await req.downloadAndInstall() }
let file = try AVAudioFile(forReading: URL(fileURLWithPath: args[1]))
let analyzer = SpeechAnalyzer(modules: [tr])
var segs: [[String: Any]] = []
var full = ""
let collector = Task {
    for try await r in tr.results {
        let t = String(r.text.characters)
        var start = Double.nan, end = Double.nan
        var confs: [Double] = []
        for run in r.text.runs {
            if let tr = run.audioTimeRange { if start.isNaN { start = tr.start.seconds }; end = tr.end.seconds }
            if let c = run.transcriptionConfidence { confs.append(c) }
        }
        segs.append(["start": start.isNaN ? 0 : start, "end": end.isNaN ? 0 : end, "text": t.trimmingCharacters(in: .whitespacesAndNewlines),
                     "conf": confs.isEmpty ? -1 : confs.reduce(0, +) / Double(confs.count)])
        full += t
    }
}
if let last = try await analyzer.analyzeSequence(from: file) { try await analyzer.finalizeAndFinish(through: last) } else { await analyzer.cancelAndFinishNow() }
try await collector.value
let out: [String: Any] = ["text": full.trimmingCharacters(in: .whitespacesAndNewlines), "segments": segs, "locale": loc.identifier, "installed": installed]
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: out, options: [.sortedKeys]))
