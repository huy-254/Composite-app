"""Developer tool: draw the model-tree icons and write them to cwl/ui/icons_data.py.

Run:  python tools/make_icons.py   (needs Pillow; the app itself does not)
Icons are drawn on a 24x24 grid at 4x scale and downsampled for smooth edges.
"""
import base64
import io
import math
from pathlib import Path

from PIL import Image, ImageDraw

S = 64          # drawing size; icons are downsampled to 16 px (18 px for the top-level items)
TOP = {"materials", "laminates", "geometry", "structure", "beam", "solution"}
INK = (51, 65, 85, 255)          # outline


def rgb(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def foil(x0, x1, yc, t, n=40):
    up = [(x0 + (x1 - x0) * u, yc - t * 5 * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u ** 2
                                             + 0.2843 * u ** 3 - 0.1015 * u ** 4) * (x1 - x0))
          for u in [(1 - math.cos(math.pi * i / n)) / 2 for i in range(n + 1)]]
    lo = [(x, 2 * yc - y) for x, y in reversed(up)]
    return up + lo


def layers(d, x0, x1, ys, colors, h=9, skew=0):
    for y, c in zip(ys, colors):
        d.polygon([(x0 + skew, y), (x1 + skew, y), (x1, y + h), (x0, y + h)], fill=rgb(c), outline=INK, width=3)


def draw(name):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if name == "materials":            # a ply: fibre layer with fibres
        d.rounded_rectangle([6, 22, 58, 42], radius=6, fill=rgb("#FDBA74"), outline=INK, width=3)
        for x in range(14, 54, 8):
            d.line([(x, 25), (x - 6, 39)], fill=rgb("#C2410C"), width=3)
        d.ellipse([40, 4, 60, 24], fill=rgb("#22C55E"), outline=INK, width=3)
        d.line([(50, 9), (50, 19)], fill=(255, 255, 255, 255), width=4)
        d.line([(45, 14), (55, 14)], fill=(255, 255, 255, 255), width=4)
    elif name == "laminates":          # stack of plies
        layers(d, 6, 46, [10, 22, 34, 46], ["#93C5FD", "#FDBA74", "#86EFAC", "#93C5FD"], h=9, skew=10)
    elif name == "geometry":           # wing planform with spars
        d.polygon([(4, 18), (34, 18), (60, 26), (60, 38), (34, 46), (4, 46)], fill=rgb("#BFDBFE"), outline=rgb("#1D4ED8"),
                  width=3)
        d.line([(4, 26), (34, 26), (60, 30)], fill=rgb("#EA580C"), width=3)
        d.line([(4, 38), (34, 38), (60, 35)], fill=rgb("#EA580C"), width=3)
    elif name == "airfoil":
        d.polygon(foil(4, 60, 34, 0.22), fill=rgb("#BFDBFE"), outline=rgb("#1D4ED8"), width=3)
    elif name == "ribs":
        d.polygon([(4, 16), (60, 22), (60, 42), (4, 48)], fill=rgb("#E0F2FE"), outline=rgb("#0369A1"), width=3)
        for x in (16, 30, 44):
            y0, y1 = 16 + 6 * x / 56, 48 - 6 * x / 56
            d.line([(x, y0), (x, y1)], fill=rgb("#B45309"), width=5)
    elif name == "structure":          # I-beam
        d.polygon([(10, 8), (54, 8), (54, 18), (37, 18), (37, 46), (54, 46), (54, 56), (10, 56), (10, 46), (27, 46),
                   (27, 18), (10, 18)], fill=rgb("#94A3B8"), outline=INK, width=3)
    elif name == "section":            # airfoil section with two spars
        d.polygon(foil(3, 61, 32, 0.24), fill=(255, 255, 255, 255), outline=rgb("#1D4ED8"), width=3)
        d.rectangle([18, 22, 24, 42], fill=rgb("#EA580C"))
        d.rectangle([40, 25, 45, 39], fill=rgb("#EA580C"))
    elif name == "viewer":             # eye
        d.ellipse([4, 16, 60, 48], fill=(255, 255, 255, 255), outline=rgb("#0E7490"), width=4)
        d.ellipse([22, 20, 42, 44], fill=rgb("#06B6D4"), outline=rgb("#0E7490"), width=3)
        d.ellipse([28, 26, 36, 38], fill=INK)
    elif name == "beam":               # clamped beam with nodes
        d.rectangle([4, 10, 12, 54], fill=rgb("#CBD5E1"), outline=INK, width=3)
        for y in range(14, 54, 8):
            d.line([(4, y + 6), (12, y)], fill=INK, width=2)
        d.rectangle([12, 26, 60, 38], fill=rgb("#60A5FA"), outline=INK, width=3)
        for x in (26, 40, 54):
            d.ellipse([x - 4, 28, x + 4, 36], fill=(255, 255, 255, 255), outline=INK, width=2)
    elif name == "solution":           # coloured bar chart
        for x, h, c in ((8, 22, "#60A5FA"), (24, 34, "#34D399"), (40, 46, "#F59E0B")):
            d.rectangle([x, 58 - h, x + 12, 58], fill=rgb(c), outline=INK, width=3)
        d.line([(4, 59), (60, 59)], fill=INK, width=3)
    elif name == "loads":              # two red arrows down
        for x in (20, 44):
            d.line([(x, 6), (x, 40)], fill=rgb("#DC2626"), width=6)
            d.polygon([(x - 10, 36), (x + 10, 36), (x, 54)], fill=rgb("#DC2626"))
        d.line([(6, 58), (58, 58)], fill=INK, width=4)
    elif name == "modal":              # vibration mode
        pts = [(4 + i, 32 - 18 * math.sin(2 * math.pi * i / 56 * 1.0)) for i in range(0, 57, 2)]
        d.line(pts, fill=rgb("#7C3AED"), width=6, joint="curve")
        d.line([(4, 32), (60, 32)], fill=rgb("#C4B5FD"), width=2)
    elif name == "static":             # bent cantilever with a tip load
        d.rectangle([4, 12, 10, 52], fill=rgb("#CBD5E1"), outline=INK, width=2)
        pts = [(10 + i, 22 + 0.006 * i ** 2) for i in range(0, 45, 3)]
        d.line(pts, fill=rgb("#2563EB"), width=7, joint="curve")
        d.line([(54, 30), (54, 54)], fill=rgb("#DC2626"), width=5)
        d.polygon([(47, 50), (61, 50), (54, 61)], fill=rgb("#DC2626"))
    elif name == "result":             # contour plot (blue to red bands)
        bands = ["#1D4ED8", "#06B6D4", "#22C55E", "#FACC15", "#EF4444"]
        for i, c in enumerate(bands):
            d.rectangle([8 + i * 10, 12, 18 + i * 10, 52], fill=rgb(c))
        d.rectangle([8, 12, 58, 52], outline=INK, width=3)
    elif name == "safety":             # green shield with a check
        d.polygon([(32, 4), (56, 12), (54, 36), (32, 60), (10, 36), (8, 12)], fill=rgb("#22C55E"), outline=rgb("#15803D"),
                  width=3)
        d.line([(20, 32), (29, 41), (45, 23)], fill=(255, 255, 255, 255), width=6, joint="curve")
    elif name == "plydetail":          # magnifier over layers
        layers(d, 4, 40, [30, 40, 50], ["#93C5FD", "#FDBA74", "#93C5FD"], h=7)
        d.ellipse([22, 4, 52, 34], fill=(255, 255, 255, 180), outline=INK, width=4)
        d.line([(48, 30), (60, 44)], fill=INK, width=7)
    elif name == "ply":                # one UD ply
        d.rounded_rectangle([4, 22, 60, 42], radius=5, fill=rgb("#FDBA74"), outline=INK, width=3)
        for x in range(12, 58, 8):
            d.line([(x, 25), (x - 6, 39)], fill=rgb("#C2410C"), width=3)
    elif name == "laminate":           # small stack
        layers(d, 4, 50, [14, 26, 38], ["#93C5FD", "#FDBA74", "#93C5FD"], h=10, skew=8)
    return img


NAMES = ["materials", "laminates", "geometry", "structure", "beam", "solution", "airfoil", "ribs", "section", "viewer",
         "loads", "modal", "static", "result", "safety", "plydetail", "ply", "laminate"]


def main():
    out = ['"""Model-tree icons (PNG, base64). Generated by tools/make_icons.py - do not edit."""', "", "ICONS = {"]
    sheet = Image.new("RGBA", (len(NAMES) * 40, 40), (232, 238, 246, 255))
    for i, name in enumerate(NAMES):
        size = 18 if name in TOP else 16
        img = draw(name).resize((size, size), Image.LANCZOS)
        sheet.paste(img.resize((32, 32), Image.NEAREST), (i * 40 + 4, 4), img.resize((32, 32), Image.NEAREST))
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        out.append(f'    "{name}": "{base64.b64encode(buf.getvalue()).decode()}",')
    out.append("}")
    target = Path(__file__).resolve().parent.parent / "cwl" / "ui" / "icons_data.py"
    target.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Wrote {len(NAMES)} icons to {target}")
    return sheet


APP_ICONS = {  # edition -> (background, file stem of the .png in cwl/ui, .ico in packaging)
    "full": ((37, 99, 235, 255), "app_icon", "app"),                 # blue: Composite Wing Lab
    "laminate": ((234, 88, 12, 255), "app_icon_laminate", "app_laminate"),   # orange: Composite Lab
    "wing": ((13, 148, 136, 255), "app_icon_wing", "app_wing"),      # teal: Wing Structure Lab
}


def make_app_icon():
    """Application icons: a rounded square with a white wing planform and a laminate stripe, one colour
    per program (Composite Wing Lab, Composite Lab, Wing Structure Lab)."""
    root = Path(__file__).resolve().parent.parent
    size = 256
    (root / "packaging").mkdir(exist_ok=True)
    for key, (bg, png, ico) in APP_ICONS.items():
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([8, 8, size - 8, size - 8], radius=48, fill=bg)
        wing = [(30, 150), (110, 92), (230, 104), (230, 132), (110, 176)]
        d.polygon(wing, fill=(255, 255, 255, 255))
        d.line([(110, 92), (110, 176)], fill=bg, width=6)
        stripe = [(253, 186, 116, 255), (147, 197, 253, 255), (253, 186, 116, 255)] if key != "laminate" else \
            [(255, 255, 255, 255), (253, 230, 138, 255), (255, 255, 255, 255)]
        for i, color in enumerate(stripe):
            y = 196 + i * 12
            d.rounded_rectangle([60, y, 196, y + 8], radius=3, fill=color)
        img.resize((64, 64), Image.LANCZOS).save(root / "cwl" / "ui" / f"{png}.png", optimize=True)
        img.save(root / "packaging" / f"{ico}.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                                           (128, 128), (256, 256)])
    print("Wrote the application icons (cwl/ui/app_icon*.png, packaging/app*.ico)")


if __name__ == "__main__":
    import sys
    sheet = main()
    if len(sys.argv) > 1:
        sheet.save(sys.argv[1])        # preview sheet of all icons
    make_app_icon()
