// Reads text from every .png in a folder with macOS Vision. Prints JSON
// {file: [[text, confidence, midX, midY, width, height], ...]} (box in 0-1 image units).
// Usage: ocr <folder> [fast]   (used by read_captions.py, which compiles it)
import Foundation
import Vision
import AppKit

let dir = CommandLine.arguments[1]
let files = try FileManager.default.contentsOfDirectory(atPath: dir).filter { $0.hasSuffix(".png") }.sorted()
var out: [String: [[Any]]] = [:]
for f in files {
    let url = URL(fileURLWithPath: dir).appendingPathComponent(f)
    guard let img = NSImage(contentsOf: url),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = CommandLine.arguments.count > 2 ? .fast : .accurate
    req.usesLanguageCorrection = true
    req.recognitionLanguages = ["en-US", "ja-JP"]
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    let obs = (req.results ?? []).sorted { $0.boundingBox.minY > $1.boundingBox.minY }
    out[f] = obs.compactMap { o -> [Any]? in
        guard let c = o.topCandidates(1).first else { return nil }
        let b = o.boundingBox
        return [c.string, Double(c.confidence), Double(b.midX), Double(b.midY), Double(b.width), Double(b.height)]
    }
}
let data = try JSONSerialization.data(withJSONObject: out, options: [.sortedKeys])
FileHandle.standardOutput.write(data)
