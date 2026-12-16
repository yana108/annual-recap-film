// Compile on macOS:
//   swiftc -O cutout.swift -o cutout
// Usage:
//   ./cutout <input_image> <output.png> [--keep-frame]
import Foundation
import Vision
import CoreImage
import AppKit

guard CommandLine.arguments.count >= 3 else {
    fputs("Usage: cutout <input> <output.png> [--keep-frame]\n", stderr)
    exit(1)
}

let inURL = URL(fileURLWithPath: CommandLine.arguments[1])
let outURL = URL(fileURLWithPath: CommandLine.arguments[2])
let keepFrame = CommandLine.arguments.contains("--keep-frame")

guard let ciImage = CIImage(contentsOf: inURL) else {
    fputs("Failed to load image: \(inURL.path)\n", stderr)
    exit(1)
}

let request = VNGenerateForegroundInstanceMaskRequest()
let handler = VNImageRequestHandler(ciImage: ciImage, options: [:])
try handler.perform([request])

guard let result = request.results?.first else {
    fputs("No foreground mask found\n", stderr)
    exit(2)
}

let maskedBuffer = try result.generateMaskedImage(
    ofInstances: result.allInstances,
    from: handler,
    croppedToInstancesExtent: !keepFrame
)

let outCI = CIImage(cvPixelBuffer: maskedBuffer)
let ctx = CIContext()
guard let cgImg = ctx.createCGImage(outCI, from: outCI.extent) else {
    fputs("Failed to create CGImage\n", stderr)
    exit(3)
}

let rep = NSBitmapImageRep(cgImage: cgImg)
guard let pngData = rep.representation(using: .png, properties: [:]) else {
    fputs("Failed to encode PNG\n", stderr)
    exit(4)
}

try pngData.write(to: outURL)
print("OK \(cgImg.width)x\(cgImg.height) -> \(outURL.path)")
