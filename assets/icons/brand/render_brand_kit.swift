import SwiftUI
import AppKit

// Renders flagship tactile 1024x1024 macOS App Icons (Obsidian Titanium Glass & Brushed Silver Aluminum)
// directly from the exact 30-degree isometric Cutaway Core geometry with CNC specular bevels,
// recessed chamber shadow, and 3-facet crystalline sapphire-cyan compute core.
// Also renders brand-kit-preview.png showing both finishes, 3D facets, monochrome, 16px, menu bar, and Dock.

let brandDirURL = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
let brandDir = brandDirURL.path
let oldIconPath = brandDirURL.deletingLastPathComponent().appendingPathComponent("spark-v2-b-grille.png").path

extension Color {
    init(hex: UInt32, alpha: Double = 1.0) {
        self.init(
            red: Double((hex >> 16) & 0xFF) / 255.0,
            green: Double((hex >> 8) & 0xFF) / 255.0,
            blue: Double(hex & 0xFF) / 255.0,
            opacity: alpha
        )
    }
}

struct CutawayGeometry {
    static let c30 = CGFloat(sqrt(3.0) / 2.0)
    static let s30: CGFloat = 0.5

    static func iso(_ a: CGFloat, _ b: CGFloat, _ c: CGFloat, cx: CGFloat, cy: CGFloat, scale: CGFloat) -> CGPoint {
        CGPoint(
            x: cx + (a - b) * c30 * scale,
            y: cy + ((a + b) * s30 - c) * scale
        )
    }

    static func shifted(_ pts: [CGPoint], dx: CGFloat, dy: CGFloat) -> [CGPoint] {
        pts.map { CGPoint(x: $0.x + dx, y: $0.y + dy) }
    }

    static func path(_ pts: [CGPoint]) -> Path {
        var p = Path()
        guard let first = pts.first else { return p }
        p.move(to: first)
        for pt in pts.dropFirst() { p.addLine(to: pt) }
        p.closeSubpath()
        return p
    }
}

/// Pure SwiftUI high-craft tactile Cutaway Core emblem drawn directly in vector CoreGraphics coordinates
struct CutawayCoreVector: View {
    let size: CGFloat
    let obsidianMode: Bool // true = gleaming silver walls on obsidian glass; false = dark machined walls on brushed silver

    var body: some View {
        Canvas { ctx, canvasSize in
            let s = min(canvasSize.width, canvasSize.height) / 256.0
            let cx = canvasSize.width / 2.0
            let cy = canvasSize.height / 2.0

            let R: CGFloat = 49.0
            let K: CGFloat = -2.0
            let D: CGFloat = 6.2
            let rc: CGFloat = 37.0

            let topRaw = [
                CutawayGeometry.iso(-R, -R, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, -R, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, K, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(K, K, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(K, R, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(-R, R, R, cx: cx, cy: cy, scale: s),
            ]
            let leftRaw = [
                CutawayGeometry.iso(-R, R, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(K, R, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(K, R, K, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, R, K, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, R, -R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(-R, R, -R, cx: cx, cy: cy, scale: s),
            ]
            let rightRaw = [
                CutawayGeometry.iso(R, -R, R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, -R, -R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, R, -R, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, R, K, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, K, K, cx: cx, cy: cy, scale: s),
                CutawayGeometry.iso(R, K, R, cx: cx, cy: cy, scale: s),
            ]

            let topPts = CutawayGeometry.shifted(topRaw, dx: 0, dy: -D * s)
            let leftPts = CutawayGeometry.shifted(leftRaw, dx: -D * CutawayGeometry.c30 * s, dy: D * CutawayGeometry.s30 * s)
            let rightPts = CutawayGeometry.shifted(rightRaw, dx: D * CutawayGeometry.c30 * s, dy: D * CutawayGeometry.s30 * s)

            let topPath = CutawayGeometry.path(topPts)
            let leftPath = CutawayGeometry.path(leftPts)
            let rightPath = CutawayGeometry.path(rightPts)

            // Floating Core Cube Vertices
            let p0 = CGPoint(x: cx, y: cy - rc * s)
            let p1 = CGPoint(x: cx + rc * CutawayGeometry.c30 * s, y: cy - rc * CutawayGeometry.s30 * s)
            let p2 = CGPoint(x: cx + rc * CutawayGeometry.c30 * s, y: cy + rc * CutawayGeometry.s30 * s)
            let p3 = CGPoint(x: cx, y: cy + rc * s)
            let p4 = CGPoint(x: cx - rc * CutawayGeometry.c30 * s, y: cy + rc * CutawayGeometry.s30 * s)
            let p5 = CGPoint(x: cx - rc * CutawayGeometry.c30 * s, y: cy - rc * CutawayGeometry.s30 * s)
            let cc = CGPoint(x: cx, y: cy)

            let coreHex = CutawayGeometry.path([p0, p1, p2, p3, p4, p5])
            let coreTop = CutawayGeometry.path([cc, p5, p0, p1])
            let coreLeft = CutawayGeometry.path([cc, p3, p4, p5])
            let coreRight = CutawayGeometry.path([cc, p1, p2, p3])

            // 1. Soft recessed chamber glow behind the suspended core
            let glowRect = CGRect(x: cx - 72 * s, y: cy - 72 * s, width: 144 * s, height: 144 * s)
            ctx.fill(
                Path(ellipseIn: glowRect),
                with: .radialGradient(
                    Gradient(colors: [
                        Color(hex: 0x5AC8FA, alpha: obsidianMode ? 0.34 : 0.24),
                        Color(hex: 0x0A84FF, alpha: obsidianMode ? 0.12 : 0.07),
                        .clear
                    ]),
                    center: cc, startRadius: 4 * s, endRadius: 72 * s
                )
            )

            // 2. Outer Machined Walls with subtle physical drop shadow & CNC bevel gradients
            ctx.drawLayer { layer in
                layer.addFilter(.shadow(color: .black.opacity(obsidianMode ? 0.52 : 0.22), radius: 8 * s, x: 0, y: 6 * s))

                if obsidianMode {
                    // Anodized silver-titanium walls on obsidian glass
                    layer.fill(topPath, with: .linearGradient(
                        Gradient(colors: [Color(hex: 0xFFFFFF), Color(hex: 0xE2EAF5)]),
                        startPoint: CGPoint(x: cx, y: cy - 104 * s),
                        endPoint: CGPoint(x: cx, y: cy - 28 * s)
                    ))
                    layer.fill(leftPath, with: .linearGradient(
                        Gradient(colors: [Color(hex: 0xD1DCEB), Color(hex: 0x99A9BF)]),
                        startPoint: CGPoint(x: cx - 90 * s, y: cy - 46 * s),
                        endPoint: CGPoint(x: cx - 5 * s, y: cy + 100 * s)
                    ))
                    layer.fill(rightPath, with: .linearGradient(
                        Gradient(colors: [Color(hex: 0x9EADBF), Color(hex: 0x697990)]),
                        startPoint: CGPoint(x: cx + 90 * s, y: cy - 46 * s),
                        endPoint: CGPoint(x: cx + 5 * s, y: cy + 100 * s)
                    ))
                } else {
                    // Precision dark anodized walls on brushed silver aluminum
                    layer.fill(topPath, with: .linearGradient(
                        Gradient(colors: [Color(hex: 0x3D4A60), Color(hex: 0x263042)]),
                        startPoint: CGPoint(x: cx, y: cy - 104 * s),
                        endPoint: CGPoint(x: cx, y: cy - 28 * s)
                    ))
                    layer.fill(leftPath, with: .linearGradient(
                        Gradient(colors: [Color(hex: 0x242E40), Color(hex: 0x131924)]),
                        startPoint: CGPoint(x: cx - 90 * s, y: cy - 46 * s),
                        endPoint: CGPoint(x: cx - 5 * s, y: cy + 100 * s)
                    ))
                    layer.fill(rightPath, with: .linearGradient(
                        Gradient(colors: [Color(hex: 0x18202D), Color(hex: 0x0B0F17)]),
                        startPoint: CGPoint(x: cx + 90 * s, y: cy - 46 * s),
                        endPoint: CGPoint(x: cx + 5 * s, y: cy + 100 * s)
                    ))
                }
            }

            // Crisp CNC specular rim highlights on the 3 outer plates
            let rimOpacity = obsidianMode ? 0.65 : 0.28
            ctx.stroke(topPath, with: .color(.white.opacity(rimOpacity)), lineWidth: max(0.8, 1.3 * s))
            ctx.stroke(leftPath, with: .color(.white.opacity(rimOpacity * 0.45)), lineWidth: max(0.6, 1.0 * s))
            ctx.stroke(rightPath, with: .color(.white.opacity(rimOpacity * 0.28)), lineWidth: max(0.6, 1.0 * s))

            // Subtle cyan bounce reflection along the inner edges facing the core
            var innerBounceTop = Path()
            innerBounceTop.move(to: topPts[2]); innerBounceTop.addLine(to: topPts[3]); innerBounceTop.addLine(to: topPts[4])
            ctx.stroke(innerBounceTop, with: .color(Color(hex: 0x7DD3FC, alpha: obsidianMode ? 0.55 : 0.35)), lineWidth: max(0.8, 1.5 * s))

            // 3. Suspended Crystalline Compute Core with depth shadow & 3-facet optical shading
            ctx.drawLayer { layer in
                layer.addFilter(.shadow(color: Color(hex: 0x0A84FF, alpha: obsidianMode ? 0.48 : 0.32), radius: 10 * s, x: 0, y: 4 * s))
                layer.addFilter(.shadow(color: .black.opacity(obsidianMode ? 0.55 : 0.25), radius: 6 * s, x: 0, y: 6 * s))

                layer.fill(coreTop, with: .linearGradient(
                    Gradient(colors: [Color(hex: 0xE2F7FF), Color(hex: 0x8CE0FF)]),
                    startPoint: p0, endPoint: cc
                ))
                layer.fill(coreLeft, with: .linearGradient(
                    Gradient(colors: [Color(hex: 0x6CD1FF), Color(hex: 0x26A8F5)]),
                    startPoint: p5, endPoint: p3
                ))
                layer.fill(coreRight, with: .linearGradient(
                    Gradient(colors: [Color(hex: 0x1A90FF), Color(hex: 0x0058CC)]),
                    startPoint: p1, endPoint: p3
                ))
            }

            // Razor-sharp crystal specular Y-ridges on the floating core
            var yRidge = Path()
            yRidge.move(to: p5); yRidge.addLine(to: cc); yRidge.addLine(to: p1)
            yRidge.move(to: cc); yRidge.addLine(to: p3)
            ctx.stroke(yRidge, with: .color(.white.opacity(0.68)), lineWidth: max(0.7, 1.2 * s))
            ctx.stroke(coreHex, with: .color(.white.opacity(0.35)), lineWidth: max(0.6, 1.0 * s))
        }
        .frame(width: size, height: size)
    }
}

/// Full 1024x1024 macOS standard App Icon master (824x824 continuous squircle centered in 1024x1024)
struct MacAppIconMaster: View {
    let obsidianMode: Bool
    let canvasSize: CGFloat

    var body: some View {
        let iconSize = canvasSize * (824.0 / 1024.0)
        let cornerR = canvasSize * (185.0 / 1024.0)

        ZStack {
            ZStack {
                if obsidianMode {
                    RoundedRectangle(cornerRadius: cornerR, style: .continuous)
                        .fill(
                            LinearGradient(
                                colors: [Color(hex: 0x232C3E), Color(hex: 0x131824), Color(hex: 0x0A0D14)],
                                startPoint: .topLeading, endPoint: .bottomTrailing
                            )
                        )
                    // Subtle overhead studio skylight + restrained cyan ambient core reflection
                    RoundedRectangle(cornerRadius: cornerR, style: .continuous)
                        .fill(
                            RadialGradient(
                                colors: [.white.opacity(0.11), .clear],
                                center: UnitPoint(x: 0.5, y: 0.04),
                                startRadius: 0, endRadius: iconSize * 0.72
                            )
                        )
                    RoundedRectangle(cornerRadius: cornerR, style: .continuous)
                        .fill(
                            RadialGradient(
                                colors: [Color(hex: 0x5AC8FA, alpha: 0.14), .clear],
                                center: .center,
                                startRadius: 0, endRadius: iconSize * 0.56
                            )
                        )
                } else {
                    RoundedRectangle(cornerRadius: cornerR, style: .continuous)
                        .fill(
                            LinearGradient(
                                colors: [Color(hex: 0xF5F8FC), Color(hex: 0xD7DFE9), Color(hex: 0xB3BFCE)],
                                startPoint: .topLeading, endPoint: .bottomTrailing
                            )
                        )
                    RoundedRectangle(cornerRadius: cornerR, style: .continuous)
                        .fill(
                            RadialGradient(
                                colors: [.white.opacity(0.62), .clear],
                                center: UnitPoint(x: 0.25, y: 0.12),
                                startRadius: 0, endRadius: iconSize * 0.78
                            )
                        )
                }

                CutawayCoreVector(size: iconSize * 0.78, obsidianMode: obsidianMode)
            }
            .frame(width: iconSize, height: iconSize)
            .overlay(
                RoundedRectangle(cornerRadius: cornerR, style: .continuous)
                    .strokeBorder(
                        LinearGradient(
                            colors: [.white.opacity(obsidianMode ? 0.36 : 0.85), .white.opacity(0.08), .black.opacity(0.32)],
                            startPoint: .top, endPoint: .bottom
                        ),
                        lineWidth: max(1.0, canvasSize * (5.0 / 1024.0))
                    )
            )
            .shadow(color: .black.opacity(0.30), radius: canvasSize * (26.0 / 1024.0), x: 0, y: canvasSize * (16.0 / 1024.0))
        }
        .frame(width: canvasSize, height: canvasSize)
    }
}

func loadImg(_ path: String) -> NSImage {
    guard let img = NSImage(contentsOfFile: path) else { fatalError("Missing \(path)") }
    return img
}

func renderSVG(_ path: String, size: Int) -> NSImage {
    guard let raw = NSImage(contentsOfFile: path) else { fatalError("Missing SVG \(path)") }
    guard let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
    ) else { fatalError("Bitmap rep failed") }
    rep.size = NSSize(width: size, height: size)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    NSGraphicsContext.current?.imageInterpolation = .high
    NSColor.clear.set()
    NSRect(x: 0, y: 0, width: size, height: size).fill()
    raw.draw(in: NSRect(x: 0, y: 0, width: size, height: size),
             from: NSRect(origin: .zero, size: raw.size),
             operation: .sourceOver, fraction: 1.0)
    NSGraphicsContext.restoreGraphicsState()
    let out = NSImage(size: NSSize(width: size, height: size))
    out.addRepresentation(rep)
    return out
}

struct BrandKitShowcase: View {
    let darkSVG = renderSVG(brandDir + "/rtx-spark-mark-dark.svg", size: 256)
    let lightSVG = renderSVG(brandDir + "/rtx-spark-mark-light.svg", size: 256)
    let monoBlack = renderSVG(brandDir + "/rtx-spark-mark-mono.svg", size: 128)
    let monoWhite = renderSVG(brandDir + "/rtx-spark-mark-mono-white.svg", size: 128)
    let fav16 = renderSVG(brandDir + "/rtx-spark-favicon.svg", size: 16)
    let mono16 = renderSVG(brandDir + "/rtx-spark-mark-mono-white.svg", size: 16)
    let oldIcon = loadImg(oldIconPath)

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            // Header
            HStack {
                VStack(alignment: .leading, spacing: 5) {
                    Text("RTX Spark · 方案 4「隔空方盒 Cutaway Core」最终品牌规范与图标套件")
                        .font(.system(size: 24, weight: .semibold))
                        .foregroundColor(.white.opacity(0.96))
                    Text("银铝实机剖面外壳 × 深空液态玻璃 × 悬浮三面体冷青蓝算力核（#5AC8FA / #0A84FF）")
                        .font(.system(size: 13.5))
                        .foregroundColor(.white.opacity(0.62))
                }
                Spacer()
                // Live macOS Menu Bar Preview
                HStack(spacing: 14) {
                    Text("macOS 菜单栏 18px 模板图").font(.system(size: 12)).foregroundColor(.white.opacity(0.60))
                    HStack(spacing: 10) {
                        Image(nsImage: monoWhite).resizable().interpolation(.high).frame(width: 18, height: 18)
                        Text("74W").font(.system(size: 12, weight: .medium, design: .rounded)).foregroundColor(.white.opacity(0.90))
                    }
                    .padding(.horizontal, 10).padding(.vertical, 5)
                    .background(.white.opacity(0.12))
                    .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                }
                .padding(.horizontal, 14).padding(.vertical, 10)
                .background(Color(hex: 0x141923))
                .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(.white.opacity(0.14), lineWidth: 1))
            }

            // Row 1: Two Flagship 1024px App Icon Finishes side-by-side
            HStack(spacing: 18) {
                // Obsidian Titanium (Recommended Primary)
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Text("主推 · 曜石玻璃 × 银铝剖面（AppIcon 默认主版）")
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(Color(hex: 0x5AC8FA))
                            .padding(.horizontal, 10).padding(.vertical, 4)
                            .background(Color(hex: 0x5AC8FA, alpha: 0.16))
                            .clipShape(Capsule())
                        Spacer()
                        Text("1024×1024 · Apple Squircle")
                            .font(.system(size: 11.5, design: .monospaced)).foregroundColor(.white.opacity(0.55))
                    }
                    HStack(spacing: 24) {
                        MacAppIconMaster(obsidianMode: true, canvasSize: 230)
                        VStack(alignment: .leading, spacing: 10) {
                            Text("为什么适合作为默认图标")
                                .font(.system(size: 15, weight: .semibold)).foregroundColor(.white.opacity(0.94))
                            Text("• 直接融合 DESIGN.md 三大视觉基因：深空玻璃底座 + 银铝实机外壳 + 单一冷青蓝算力核。")
                                .font(.system(size: 12.5)).foregroundColor(.white.opacity(0.76))
                            Text("• 悬浮晶体核心在暗腔内带克制环境反射，在深浅壁纸和 macOS Dock 中辨识度都极强。")
                                .font(.system(size: 12.5)).foregroundColor(.white.opacity(0.76))
                            Text("• 保留 30° 等轴精确几何与 CNC 高光细边，放大至 1024px 无任何位图毛刺。")
                                .font(.system(size: 12.5)).foregroundColor(.white.opacity(0.76))
                        }
                    }
                }
                .padding(20)
                .frame(maxWidth: .infinity)
                .background(Color(hex: 0x141923))
                .clipShape(RoundedRectangle(cornerRadius: 24, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 24, style: .continuous).stroke(.white.opacity(0.14), lineWidth: 1))

                // Brushed Silver Aluminum (Alternate)
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Text("备选 · 银铝机身 × 深空剖面（浅色硬件版）")
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(.white.opacity(0.86))
                            .padding(.horizontal, 10).padding(.vertical, 4)
                            .background(.white.opacity(0.12))
                            .clipShape(Capsule())
                        Spacer()
                        Text("已同步导出 1024px 备用")
                            .font(.system(size: 11.5, design: .monospaced)).foregroundColor(.white.opacity(0.55))
                    }
                    HStack(spacing: 24) {
                        MacAppIconMaster(obsidianMode: false, canvasSize: 230)
                        VStack(alignment: .leading, spacing: 10) {
                            Text("更偏向实机铝壳观感")
                                .font(.system(size: 15, weight: .semibold)).foregroundColor(.white.opacity(0.94))
                            Text("• 阳极氧化银铝底壳配深色机械外壳，整体明度更高，更贴近浅色桌面与 ProArt 外观。")
                                .font(.system(size: 12.5)).foregroundColor(.white.opacity(0.76))
                            Text("• 如果你更喜欢浅银底色的 Dock 风格，随时可一条命令切换打包成 AppIcon.icns。")
                                .font(.system(size: 12.5)).foregroundColor(.white.opacity(0.76))
                        }
                    }
                }
                .padding(20)
                .frame(maxWidth: .infinity)
                .background(Color(hex: 0x141923))
                .clipShape(RoundedRectangle(cornerRadius: 24, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 24, style: .continuous).stroke(.white.opacity(0.12), lineWidth: 1))
            }

            // Row 2: Vector Brand System (Dark / Light / Mono / Wordmark / 16px)
            HStack(spacing: 16) {
                // Dark & Light Faceted SVGs
                VStack(alignment: .leading, spacing: 10) {
                    Text("纯矢量三面体主标（深色 / 浅色 SVG）").font(.system(size: 12, weight: .medium)).foregroundColor(.white.opacity(0.62))
                    HStack(spacing: 12) {
                        VStack(spacing: 6) {
                            Image(nsImage: darkSVG).resizable().interpolation(.high).frame(width: 96, height: 96)
                            Text("mark-dark.svg").font(.system(size: 10.5, design: .monospaced)).foregroundColor(.white.opacity(0.55))
                        }
                        .frame(width: 146, height: 136)
                        .background(Color(hex: 0x0B0F18))
                        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(.white.opacity(0.10), lineWidth: 1))

                        VStack(spacing: 6) {
                            Image(nsImage: lightSVG).resizable().interpolation(.high).frame(width: 96, height: 96)
                            Text("mark-light.svg").font(.system(size: 10.5, design: .monospaced)).foregroundColor(Color(hex: 0x475569))
                        }
                        .frame(width: 146, height: 136)
                        .background(Color(hex: 0xF5F7FB))
                        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
                    }
                }
                .padding(16)
                .background(Color(hex: 0x141923))
                .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous).stroke(.white.opacity(0.12), lineWidth: 1))

                // Monochrome & 16px
                VStack(alignment: .leading, spacing: 10) {
                    Text("单色反白 & 16px 光学扩缝 Favicon").font(.system(size: 12, weight: .medium)).foregroundColor(.white.opacity(0.62))
                    HStack(spacing: 12) {
                        ZStack {
                            RoundedRectangle(cornerRadius: 12, style: .continuous).fill(Color.white)
                            Image(nsImage: monoBlack).resizable().interpolation(.high).frame(width: 56, height: 56)
                        }.frame(width: 82, height: 82)

                        ZStack {
                            RoundedRectangle(cornerRadius: 12, style: .continuous).fill(Color(hex: 0x0B0F18))
                                .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(.white.opacity(0.14), lineWidth: 1))
                            Image(nsImage: monoWhite).resizable().interpolation(.high).frame(width: 56, height: 56)
                        }.frame(width: 82, height: 82)

                        VStack(spacing: 6) {
                            HStack(spacing: 10) {
                                Image(nsImage: fav16).resizable().interpolation(.none).frame(width: 16, height: 16)
                                Image(nsImage: mono16).resizable().interpolation(.none).frame(width: 16, height: 16)
                            }
                            Image(nsImage: fav16).resizable().interpolation(.none).frame(width: 48, height: 48)
                                .background(Color(hex: 0x0B0F18))
                                .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                                .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).stroke(.white.opacity(0.14), lineWidth: 1))
                        }
                        .frame(width: 82, height: 82)
                    }
                    .frame(height: 136)
                }
                .padding(16)
                .background(Color(hex: 0x141923))
                .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous).stroke(.white.opacity(0.12), lineWidth: 1))

                // Wordmark & Real Context Dock
                VStack(alignment: .leading, spacing: 10) {
                    Text("Wordmark 组合 & macOS Dock 56px 实寸对比").font(.system(size: 12, weight: .medium)).foregroundColor(.white.opacity(0.62))
                    HStack(spacing: 12) {
                        VStack(spacing: 10) {
                            HStack(spacing: 10) {
                                Image(nsImage: darkSVG).resizable().interpolation(.high).frame(width: 28, height: 28)
                                Text("RTX Spark").font(.system(size: 17, weight: .semibold)).foregroundColor(.white.opacity(0.95))
                                Spacer()
                            }
                            .padding(.horizontal, 14).frame(height: 46)
                            .background(Color(hex: 0x0B0F18))
                            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                            .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(.white.opacity(0.12), lineWidth: 1))

                            HStack(spacing: 10) {
                                Image(nsImage: lightSVG).resizable().interpolation(.high).frame(width: 28, height: 28)
                                Text("RTX Spark").font(.system(size: 17, weight: .semibold)).foregroundColor(Color(hex: 0x0B1220))
                                Spacer()
                            }
                            .padding(.horizontal, 14).frame(height: 46)
                            .background(Color.white)
                            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                        }
                        .frame(width: 190)

                        // Dock tray comparing Old v2 vs New Obsidian vs New Silver (exact 1:1 64px canvas scale)
                        HStack(spacing: 18) {
                            VStack(spacing: 5) {
                                Image(nsImage: oldIcon).resizable().interpolation(.high).frame(width: 64, height: 64)
                                Text("旧版格栅").font(.system(size: 10.5)).foregroundColor(.white.opacity(0.65))
                            }
                            Divider().frame(height: 44).background(.white.opacity(0.24))
                            VStack(spacing: 5) {
                                MacAppIconMaster(obsidianMode: true, canvasSize: 64)
                                Text("新版曜石").font(.system(size: 10.5, weight: .semibold)).foregroundColor(Color(hex: 0x5AC8FA))
                            }
                            VStack(spacing: 5) {
                                MacAppIconMaster(obsidianMode: false, canvasSize: 64)
                                Text("新版银铝").font(.system(size: 10.5, weight: .medium)).foregroundColor(.white.opacity(0.88))
                            }
                        }
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                        .padding(.horizontal, 18)
                        .background(
                            LinearGradient(colors: [Color(hex: 0x263854), Color(hex: 0x39313E), Color(hex: 0x6A4837)], startPoint: .leading, endPoint: .trailing)
                        )
                        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 18, style: .continuous).stroke(.white.opacity(0.22), lineWidth: 1))
                    }
                    .frame(height: 136)
                }
                .frame(maxWidth: .infinity)
                .padding(16)
                .background(Color(hex: 0x141923))
                .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous).stroke(.white.opacity(0.12), lineWidth: 1))
            }
        }
        .padding(28)
        .frame(width: 1360)
        .background(LinearGradient(colors: [Color(hex: 0x111722), Color(hex: 0x0B0F17)], startPoint: .top, endPoint: .bottom))
    }
}

@MainActor
func savePNG<V: View>(_ view: V, scale: CGFloat, to path: String) {
    let renderer = ImageRenderer(content: view)
    renderer.scale = scale
    guard let cg = renderer.cgImage else { fatalError("Render failed for \(path)") }
    let rep = NSBitmapImageRep(cgImage: cg)
    guard let data = rep.representation(using: .png, properties: [:]) else { fatalError("PNG encode failed") }
    try! data.write(to: URL(fileURLWithPath: path))
    print("Wrote \(path) (\(cg.width)x\(cg.height))")
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)

MainActor.assumeIsolated {
    savePNG(MacAppIconMaster(obsidianMode: true, canvasSize: 1024), scale: 1.0, to: brandDir + "/AppIcon-obsidian-1024.png")
    savePNG(MacAppIconMaster(obsidianMode: false, canvasSize: 1024), scale: 1.0, to: brandDir + "/AppIcon-silver-1024.png")
    savePNG(BrandKitShowcase(), scale: 2.0, to: brandDir + "/brand-kit-preview.png")
}
