import Foundation
import Vision

let bytes = FileHandle.standardInput.readDataToEndOfFile()
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
try VNImageRequestHandler(data: bytes, options: [:]).perform([request])
for observation in request.results ?? [] {
    if let text = observation.topCandidates(1).first {
        print(text.string)
    }
}
