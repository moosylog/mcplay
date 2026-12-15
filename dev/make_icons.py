"""Regenerates the PNG/ICO icons in icons/ from the same geometry as icons/icon.svg.
Run from anywhere: python3 dev/make_icons.py   (needs Pillow)"""
from pathlib import Path
from PIL import Image, ImageDraw

S = 1024
# Geometry on a 1024 grid (shared with icon.svg)
TRI = [(232, 300), (232, 724), (600, 512)]   # play triangle (centres of the rounded stroke)
TRI_W = 64                                    # stroke width that rounds the corners
LINE = ((600, 512), (724, 512))               # connector from the tip
LINE_W = 40
DOT = (764, 512, 58)                          # connected node (x, y, r)
C1, C2 = (166, 150, 252), (86, 70, 216)       # gradient top-left -> bottom-right
GREEN = (61, 220, 151)
WHITE = (255, 255, 255)

def gradient(size):
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            px[x, y] = tuple(round(C1[i] + (C2[i] - C1[i]) * t) for i in range(3))
    return img

def mark(scale, mask_layer=None):
    """Draw triangle + connector + node on a transparent RGBA layer at `scale`."""
    layer = Image.new("RGBA", (S * scale, S * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    k = scale
    pts = [(x * k, y * k) for x, y in TRI]
    d.polygon(pts, fill=WHITE)
    w = TRI_W * k
    for a, b in zip(pts, pts[1:] + pts[:1]):
        d.line([a, b], fill=WHITE, width=w)
        for p in (a, b):
            d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=WHITE)
    (x1, y1), (x2, y2) = LINE
    d.line([(x1 * k, y1 * k), (x2 * k, y2 * k)], fill=WHITE, width=LINE_W * k)
    for px_, py_ in ((x1, y1), (x2, y2)):
        r_ = LINE_W * k / 2
        d.ellipse([px_ * k - r_, py_ * k - r_, px_ * k + r_, py_ * k + r_], fill=WHITE)
    cx, cy, r = DOT
    d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=GREEN)
    return layer

def render(size, rounded=True, inset=0.0, ss=4):
    """inset shrinks the mark toward the centre (used for the maskable icon safe zone)."""
    big = size * ss
    bg = gradient(big).convert("RGBA")
    m = mark(1)                                    # 1024 px master of the mark
    scale = (1 - 2 * inset) * big / S
    m = m.resize((round(S * scale), round(S * scale)), Image.LANCZOS)
    off = (big - m.width) // 2
    bg.alpha_composite(m, (off, off))
    if rounded:
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, big - 1, big - 1], radius=round(big * 0.225), fill=255)
        bg.putalpha(mask)
    return bg.resize((size, size), Image.LANCZOS)

out = str(Path(__file__).resolve().parent.parent / "icons") + "/"
render(512).save(out + "icon-512.png")
render(192).save(out + "icon-192.png")
render(180, rounded=False).convert("RGB").save(out + "apple-touch-icon.png")      # iOS rounds it itself
render(512, rounded=False, inset=0.10).convert("RGB").save(out + "icon-maskable-512.png")
ico = [render(s) for s in (48, 32, 16)]
ico[0].save(out + "favicon.ico", format="ICO", sizes=[(48, 48), (32, 32), (16, 16)], append_images=ico[1:])

print("icons written to", out)
