#!/usr/bin/env python3
"""
Generate the complete production SVG brand kit for RTX Spark (Cutaway Core):
  - rtx-spark-mark-dark.svg       (3-tone machined silver walls + 3-facet cyan core, for dark UI)
  - rtx-spark-mark-light.svg      (3-tone dark anodized walls + 3-facet cyan core, for light UI)
  - rtx-spark-mark-mono.svg       (pure 1-color currentColor vector for menu bar / print / engraving)
  - rtx-spark-favicon.svg         (optical-small 16px-tuned SVG favicon with widened seams)
  - rtx-spark-wordmark-dark.svg   (horizontal [Mark] RTX Spark lockup for dark README / headers)
  - rtx-spark-wordmark-light.svg  (horizontal [Mark] RTX Spark lockup for light README / docs)
"""

import math
import os

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT_DIR, exist_ok=True)

C30 = math.sqrt(3) / 2.0
S30 = 0.5


def build_geometry(cx=128.0, cy=128.0, R=48.5, K=-2.0, D=6.2, rc=36.5):
    def iso(a, b, c):
        x = cx + (a - b) * C30
        y = cy + (a + b) * S30 - c
        return (round(x, 2), round(y, 2))

    def shift(pts, dx, dy):
        return [(round(x + dx, 2), round(y + dy, 2)) for x, y in pts]

    def poly(pts):
        return "M " + " L ".join(f"{x} {y}" for x, y in pts) + " Z"

    top_raw = [iso(-R, -R, R), iso(R, -R, R), iso(R, K, R), iso(K, K, R), iso(K, R, R), iso(-R, R, R)]
    left_raw = [iso(-R, R, R), iso(K, R, R), iso(K, R, K), iso(R, R, K), iso(R, R, -R), iso(-R, R, -R)]
    right_raw = [iso(R, -R, R), iso(R, -R, -R), iso(R, R, -R), iso(R, R, K), iso(R, K, K), iso(R, K, R)]

    top_s = shift(top_raw, 0, -D)
    left_s = shift(left_raw, -D * C30, D * S30)
    right_s = shift(right_raw, D * C30, D * S30)

    # Floating core hexagon + 3 isometric cube facets
    p0 = (round(cx, 2), round(cy - rc, 2))
    p1 = (round(cx + rc * C30, 2), round(cy - rc * S30, 2))
    p2 = (round(cx + rc * C30, 2), round(cy + rc * S30, 2))
    p3 = (round(cx, 2), round(cy + rc, 2))
    p4 = (round(cx - rc * C30, 2), round(cy + rc * S30, 2))
    p5 = (round(cx - rc * C30, 2), round(cy - rc * S30, 2))
    cc = (round(cx, 2), round(cy, 2))

    return {
        "top_wall": poly(top_s),
        "left_wall": poly(left_s),
        "right_wall": poly(right_s),
        "core_hex": poly([p0, p1, p2, p3, p4, p5]),
        "core_top": poly([cc, p5, p0, p1]),
        "core_left": poly([cc, p3, p4, p5]),
        "core_right": poly([cc, p1, p2, p3]),
    }


def make_faceted_mark(g, wall_colors, core_colors, label):
    wt, wl, wr = wall_colors
    ct, cl, cr = core_colors
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="{label}">
  <g id="mark-body">
    <path d="{g['top_wall']}" fill="{wt}"/>
    <path d="{g['left_wall']}" fill="{wl}"/>
    <path d="{g['right_wall']}" fill="{wr}"/>
  </g>
  <g id="mark-accent">
    <path d="{g['core_top']}" fill="{ct}"/>
    <path d="{g['core_left']}" fill="{cl}"/>
    <path d="{g['core_right']}" fill="{cr}"/>
  </g>
</svg>
"""


def make_mono_mark(g, fill="currentColor", label="RTX Spark Monochrome Mark"):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="{label}">
  <g id="mark-body" fill="{fill}">
    <path d="{g['top_wall']}"/>
    <path d="{g['left_wall']}"/>
    <path d="{g['right_wall']}"/>
  </g>
  <g id="mark-accent" fill="{fill}">
    <path d="{g['core_hex']}"/>
  </g>
</svg>
"""


def make_favicon_svg(g_small):
    # Universal high-contrast SVG favicon: obsidian glass squircle badge + optical-small Cutaway Core
    # Ensures crisp legibility on both light and dark browser tabs regardless of media query support.
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256" role="img" aria-label="RTX Spark Favicon">
  <rect x="8" y="8" width="240" height="240" rx="56" fill="#121722"/>
  <rect x="11" y="11" width="234" height="234" rx="53" fill="none" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="6"/>
  <g transform="translate(128 128) scale(0.80) translate(-128 -128)">
    <path d="{g_small['top_wall']}" fill="#F8FAFC"/>
    <path d="{g_small['left_wall']}" fill="#CBD5E1"/>
    <path d="{g_small['right_wall']}" fill="#94A3B8"/>
    <path d="{g_small['core_top']}" fill="#C2ECFF"/>
    <path d="{g_small['core_left']}" fill="#5AC8FA"/>
    <path d="{g_small['core_right']}" fill="#0A84FF"/>
  </g>
</svg>
"""


def make_wordmark_svg(g, wall_colors, core_colors, text_color, label):
    wt, wl, wr = wall_colors
    ct, cl, cr = core_colors
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 160" width="640" height="160" role="img" aria-label="{label}">
  <g transform="translate(16 16) scale(0.5)">
    <path d="{g['top_wall']}" fill="{wt}"/>
    <path d="{g['left_wall']}" fill="{wl}"/>
    <path d="{g['right_wall']}" fill="{wr}"/>
    <path d="{g['core_top']}" fill="{ct}"/>
    <path d="{g['core_left']}" fill="{cl}"/>
    <path d="{g['core_right']}" fill="{cr}"/>
  </g>
  <text x="176" y="106" fill="{text_color}" font-family="'SF Pro Display', 'SF Pro Text', -apple-system, BlinkMacSystemFont, Inter, sans-serif" font-size="74" font-weight="600" letter-spacing="-1.6">RTX Spark</text>
</svg>
"""


def main():
    # Master geometry: D=6.2 -> 10.7px uniform outer seams, 17px moat around rc=36.5 core
    g = build_geometry(cx=128.0, cy=128.0, R=48.5, K=-2.0, D=6.2, rc=36.5)
    # Optical-small geometry (16px favicon): D=8.0 -> 13.9px seams, slightly bolder core rc=38
    g_small = build_geometry(cx=128.0, cy=128.0, R=47.0, K=-2.5, D=8.0, rc=38.0)

    files = {
        "rtx-spark-mark-dark.svg": make_faceted_mark(
            g,
            wall_colors=("#F2F6FC", "#C8D3E3", "#94A3B8"),
            core_colors=("#BFEAFF", "#5AC8FA", "#0A84FF"),
            label="RTX Spark Logo (Dark Surface)",
        ),
        "rtx-spark-mark-light.svg": make_faceted_mark(
            g,
            wall_colors=("#2B3648", "#141B26", "#46546B"),
            core_colors=("#7DD3FC", "#0EA5E9", "#0A84FF"),
            label="RTX Spark Logo (Light Surface)",
        ),
        "rtx-spark-mark-mono.svg": make_mono_mark(g, fill="#0B1220"),
        "rtx-spark-mark-mono-white.svg": make_mono_mark(g, fill="#FFFFFF", label="RTX Spark Monochrome Mark (White)"),
        "rtx-spark-favicon.svg": make_favicon_svg(g_small),
        "rtx-spark-wordmark-dark.svg": make_wordmark_svg(
            g, ("#F2F6FC", "#C8D3E3", "#94A3B8"), ("#BFEAFF", "#5AC8FA", "#0A84FF"), "#F1F5F9", "RTX Spark Wordmark (Dark)"
        ),
        "rtx-spark-wordmark-light.svg": make_wordmark_svg(
            g, ("#2B3648", "#141B26", "#46546B"), ("#7DD3FC", "#0EA5E9", "#0A84FF"), "#0B1220", "RTX Spark Wordmark (Light)"
        ),
    }

    for name, content in files.items():
        p = os.path.join(OUT_DIR, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Wrote {p} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
