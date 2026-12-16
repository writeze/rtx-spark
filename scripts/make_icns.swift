import SwiftUI
import AppKit

// Renders an Apple-standard macOS App Icon canvas (824x824 continuous squircle centered in 1024x1024)
// so Dock/Finder sizing matches native macOS applications cleanly.
struct MacAppIconCanvas: View {
    let image: NSImage
    var body: some View {
        ZStack {
            Image(nsImage: image)
                .resizable()
                .interpolation(.high)
                .aspectRatio(contentMode: .fill)
                .frame(width: 824, height: 824)
                .clipShape(RoundedRectangle(cornerRadius: 185, style: .continuous))
                .overlay(
                    RoundedRectangle(cornerRadius: 185, style: .continuous)
                        .strokeBorder(
                            LinearGradient(
                                colors: [.white.opacity(0.62), .white.opacity(0.14), .black.opacity(0.18)],
                                startPoint: .top, endPoint: .bottom
                            ),
                            lineWidth: 6
                        )
                )
                .shadow(color: .black.opacity(0.28), radius: 28, x: 0, y: 18)
        }
        .frame(width: 1024, height: 1024)
    }
}

let args = CommandLine.arguments
guard args.count >= 3 else {
    fputs("Usage: make_icns <input.png> <output_1024.png>\n", stderr)
    exit(1)
}
guard let img = NSImage(contentsOfFile: args[1]) else {
    fputs("Failed to load image: \(args[1])\n", stderr)
    exit(1)
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)

MainActor.assumeIsolated {
    let renderer = ImageRenderer(content: MacAppIconCanvas(image: img))
    renderer.scale = 1.0
    guard let cg = renderer.cgImage else {
        fputs("Failed to render icon canvas\n", stderr)
        exit(1)
    }
    let rep = NSBitmapImageRep(cgImage: cg)
    guard let data = rep.representation(using: .png, properties: [:]) else {
        fputs("Failed to encode PNG\n", stderr)
        exit(1)
    }
    try! data.write(to: URL(fileURLWithPath: args[2]))
    print("Rendered macOS icon master: \(args[2]) (\(cg.width)x\(cg.height))")
}
