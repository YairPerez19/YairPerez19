"""Genera assets/hero.svg: tres figuras escritas en glifos.

Uso: python scripts/build_hero.py [--preview]   (requiere Pillow y numpy)

Las imágenes de origen van en scripts/source/{tomioka,tokito,akaza}.png (no se versionan).
Cada imagen se muestrea a una rejilla; la densidad del carácter (rampa de Paul Bourke) sale de
la luminosidad (o su inverso) y se recorta con una viñeta para aislar al personaje.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "source"
OUT = ROOT.parent / "assets"

W, H = 1280, 660
BG, FG, MUTED = "#0e0e10", "#f4f4f5", "#a1a1aa"
RAMP = " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
CW, CH = 4.5, 7.5  # celda en px (fuente mono de 7.5px, avance 0.6em)
LEVELS = 6
MONO = "ui-monospace,'SFMono-Regular',Menlo,Consolas,'Liberation Mono',monospace"

# crop = (x0, y0, x1, y1) en fracción de la imagen; invert = figura oscura sobre fondo claro.
FIGURES = [
    dict(file="tomioka", label="Giyu Tomioka", tint="#6aa0ff", crop=(0.30, 0.06, 0.72, 0.80),
         invert=False, lo=90, hi=99.0, gamma=0.55, vig=1.1),
    dict(file="tokito", label="Muichiro Tokito", tint="#5fd6c8", crop=(0.16, 0.0, 0.70, 1.0),
         invert=True, lo=72, hi=98.5, gamma=1.2, vig=1.0),
    dict(file="akaza", label="Akaza", tint="#ff6b6b", crop=(0.0, 0.06, 0.44, 1.0),
         invert=False, lo=62, hi=99.5, gamma=1.1, vig=1.0),
]
AREA_W, AREA_H = 400, 480  # zona de cada figura
GAP = (W - 3 * AREA_W) // 4


def density(cfg: dict, cols: int, rows: int) -> np.ndarray:
    img = Image.open(SRC / f"{cfg['file']}.png").convert("RGB")
    x0, y0, x1, y1 = cfg["crop"]
    img = img.crop((int(x0 * img.width), int(y0 * img.height), int(x1 * img.width), int(y1 * img.height)))
    # Mantener proporción dentro de la rejilla (la celda es más alta que ancha).
    aspect = (img.width / img.height) * (CH / CW)
    w, h = (cols, cols / aspect) if cols / aspect <= rows else (rows * aspect, rows)
    w, h = max(1, int(round(w))), max(1, int(round(h)))
    small = img.resize((w, h), Image.LANCZOS)
    lum = np.asarray(small.convert("L"), dtype=np.float32) / 255
    if cfg["invert"]:
        lum = 1 - lum
    lo, hi = np.percentile(lum, [cfg["lo"], cfg["hi"]])  # normaliza por percentiles de la propia imagen
    d = np.clip((lum - lo) / max(hi - lo, 1e-3), 0, 1) ** cfg["gamma"]
    # Realce de bordes (Sobel) para definir rasgos y contornos.
    g = np.asarray(small.convert("L").filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    edge = np.hypot(gx, gy)
    edge = np.clip(edge / max(np.percentile(edge, 98), 1e-3), 0, 1)
    d = np.clip(d + edge * np.clip(d * 4, 0, 1) * cfg.get("edge", 0.5), 0, 1)
    # Viñeta elíptica para aislar la figura del fondo.
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    d *= np.clip((cfg["vig"] + 0.25 - r) / 0.45, 0, 1)
    out = np.zeros((rows, cols), dtype=np.float32)
    oy, ox = (rows - h) // 2, (cols - w) // 2
    out[oy:oy + h, ox:ox + w] = d
    return out


def row_svg(y: float, chars: list[tuple[str, int]], x: float, cols: int) -> str:
    """Una fila como <text> con tspans agrupados por nivel de gris."""
    spans, cur, buf = [], None, ""
    for ch, lv in chars:
        if lv != cur and buf:
            spans.append((cur, buf))
            buf = ""
        cur = lv
        buf += ch
    if buf:
        spans.append((cur, buf))
    if all(not s.strip() for _, s in spans):
        return ""
    inner = "".join(
        (f'<tspan class="l{lv}">{s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")}</tspan>' if s.strip() else s)
        for lv, s in spans
    )
    return f'<text x="{x:.1f}" y="{y:.1f}" textLength="{cols * CW:.1f}" lengthAdjust="spacing" xml:space="preserve">{inner}</text>'


def build(preview: bool = False) -> None:
    cols, rows = int(AREA_W / CW), int(AREA_H / CH)
    css = [
        f"text{{font-family:{MONO};font-size:{CH}px}}",
        ".s{font-family:system-ui,'Segoe UI',Roboto,Helvetica,Arial,sans-serif}",
        "@keyframes in{from{opacity:0}to{opacity:1}}",
        ".fig{animation:in 1.2s ease-out both}",
        "@media (prefers-reduced-motion:reduce){.fig{animation:none}}",
    ]
    body, prev = [], Image.new("RGB", (W, H), BG)
    pd = ImageDraw.Draw(prev)
    pfont = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 8) if preview else None

    for i, cfg in enumerate(FIGURES):
        d = density(cfg, cols, rows)
        ox = GAP + i * (AREA_W + GAP)
        oy = 150
        css.append(f".f{i} .l1{{opacity:.25}}.f{i} .l2{{opacity:.4}}.f{i} .l3{{opacity:.58}}"
                   f".f{i} .l4{{opacity:.76}}.f{i} .l5{{opacity:1}}.f{i}{{fill:{cfg['tint']};animation-delay:{0.2 + i * 0.25}s}}")
        rows_svg = []
        for r in range(rows):
            chars = []
            for c in range(cols):
                v = float(d[r, c])
                idx = int(round(v * (len(RAMP) - 1)))
                lv = 0 if idx == 0 else min(LEVELS - 1, 1 + int(v * (LEVELS - 1)))
                chars.append((RAMP[idx], lv))
                if preview and idx:
                    pd.text((ox + c * CW, oy + r * CH), RAMP[idx], font=pfont,
                            fill=tuple(int(int(cfg["tint"][k:k + 2], 16) * (0.3 + 0.7 * v)) for k in (1, 3, 5)))
            s = row_svg(oy + (r + 1) * CH - 1.5, chars, ox, cols)
            if s:
                rows_svg.append(s)
        body.append(f'<g class="fig f{i}" aria-hidden="true">{"".join(rows_svg)}</g>')
        body.append(f'<text class="s" x="{ox + AREA_W / 2}" y="{oy + AREA_H + 28}" text-anchor="middle" '
                    f'font-size="12" letter-spacing="2" fill="{MUTED}" style="text-transform:uppercase">{cfg["label"]}</text>')

    title = (
        f'<text class="s" x="64" y="92" font-size="64" font-weight="600" letter-spacing="-2" fill="{FG}">Yair Pérez</text>'
        f'<text x="68" y="124" font-size="14" letter-spacing="1" fill="{MUTED}" style="font-size:14px">'
        "Desarrollador web full stack · sitios divertidos e interactivos</text>"
    )
    label = "Yair Pérez — Desarrollador web full stack. Retratos de Giyu Tomioka, Muichiro Tokito y Akaza escritos en glifos."
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="{label}"><title>{label}</title><style>{"".join(css)}</style>'
        f'<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>{title}{"".join(body)}</svg>'
    )
    OUT.mkdir(exist_ok=True)
    (OUT / "hero.svg").write_text(svg, encoding="utf-8")
    print(f"assets/hero.svg · {len(svg) / 1024:.0f} KB")
    if preview:
        pd.text((64, 50), "Yair Pérez", fill=FG, font=ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 56))
        prev.save(ROOT / "preview.png")


if __name__ == "__main__":
    build("--preview" in sys.argv)
