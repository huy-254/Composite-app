"""Developer tool: draw the three application icons (LamiCalc, WingStruct, AeroComp Studio).

Called by tools/make_icons.py. Each icon is drawn at 1024 px and scaled down; every program has its own
picture (not only its own colour) so that they can be told apart at 16 px:
    LamiCalc         orange   stack of plies with fibres at 0 / 45 / -45 / 90 degrees
    WingStruct       teal     airfoil section with two C spars (caps follow the skin)
    AeroComp Studio  blue     wing planform with two spars and a ply-stack badge
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 1024  # drawing size


def gradient_square(top, bottom, radius=200):
    grad = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,)
        d.line([(0, y), (S, y)], fill=c)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([32, 32, S - 32, S - 32], radius=radius, fill=255)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)
    # soft highlight on top half
    hl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([32, 32, S - 32, S // 2], radius=radius, fill=(255, 255, 255, 28))
    hm = Image.new("L", (S, S), 0)
    hm.paste(mask, (0, 0))
    return img


def shadow(layer, offset=(0, 18), blur=22, alpha=90):
    a = layer.split()[3].point(lambda v: min(v, alpha))
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sh.putalpha(a)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    out.paste(sh, offset, sh)
    return Image.alpha_composite(out, layer)


def naca(x, t=0.12, m=0.02, p=0.4):
    yt = 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4)
    yc = m / p ** 2 * (2 * p * x - x * x) if x < p else m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * x - x * x)
    return yc + yt, yc - yt


# laminate app: ply stack
def icon_laminate():
    img = gradient_square((251, 146, 60), (194, 65, 12))
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    angles = [90, -45, 45, 0]           # bottom -> top
    colors = [(255, 237, 213), (254, 215, 170), (255, 247, 237), (255, 255, 255)]
    w, h, skew = 520, 250, 150
    for i, (ang, col) in enumerate(zip(angles, colors)):
        y0 = 620 - i * 95
        x0 = 170 + i * 8
        quad = [(x0 + skew, y0 - h), (x0 + skew + w, y0 - h), (x0 + w, y0), (x0, y0)]
        # side thickness
        side = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + 34), (x0, y0 + 34)]
        side2 = [(x0 + w, y0), (x0 + skew + w, y0 - h), (x0 + skew + w, y0 - h + 34), (x0 + w, y0 + 34)]
        d.polygon(side, fill=(154, 52, 18))
        d.polygon(side2, fill=(124, 45, 18))
        d.polygon(quad, fill=col)
        # fibre lines clipped to the top face
        m = Image.new("L", (S, S), 0)
        ImageDraw.Draw(m).polygon(quad, fill=255)
        fl = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fl)
        fib = (234, 88, 12, 255) if i == len(angles) - 1 else (251, 146, 60, 200)
        # direction in the face plane: 0 deg along x, 90 deg along the skewed depth axis
        ux, uy = 1.0, 0.0
        vx, vy = skew / h, -1.0
        a = math.radians(ang)
        dirx = math.cos(a) * ux * w / 2 + math.sin(a) * vx * h / 2
        diry = math.cos(a) * uy * w / 2 + math.sin(a) * vy * h / 2
        n = math.hypot(dirx, diry)
        dirx, diry = dirx / n, diry / n
        px, py = -diry, dirx
        cx, cy = x0 + w / 2 + skew / 2, y0 - h / 2
        for k in range(-14, 15):
            ox, oy = cx + px * k * 44, cy + py * k * 44
            fd.line([(ox - dirx * 900, oy - diry * 900), (ox + dirx * 900, oy + diry * 900)], fill=fib, width=14)
        lay.paste(fl, (0, 0), Image.composite(fl, Image.new("RGBA", (S, S)), m).split()[3])
        d.polygon(quad, outline=(154, 52, 18), width=6)
    img = Image.alpha_composite(img, shadow(lay))
    return img


# wing app: airfoil box with two spars
def icon_wing():
    img = gradient_square((45, 212, 191), (15, 118, 110))
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, yc, sc = 110, 545, 804
    xs = [(1 - math.cos(math.pi * i / 200)) / 2 for i in range(201)]
    up = [(x0 + x * sc, yc - naca(x, 0.16)[0] * sc * 1.9) for x in xs]
    lo = [(x0 + x * sc, yc - naca(x, 0.16)[1] * sc * 1.9) for x in xs]
    poly = up + lo[::-1]
    d.polygon(poly, fill=(255, 255, 255))
    # cells: darker box between the spars
    def surf(x):
        u, l = naca(x, 0.16)
        return yc - u * sc * 1.9, yc - l * sc * 1.9
    f, r = 0.18, 0.62
    box = [(x0 + x * sc, surf(x)[0] + 34) for x in [f + (r - f) * i / 40 for i in range(41)]] + \
          [(x0 + x * sc, surf(x)[1] - 34) for x in [r - (r - f) * i / 40 for i in range(41)]]
    d.polygon(box, fill=(204, 251, 241))
    cl, tc, ww = 100 / sc, 36, 22 / sc   # cap length inward, cap thickness (px), web half width
    for x, inward in ((f, 1), (r, -1)):
        # C-section spar: caps only on the box side of the web, web runs skin to skin
        lo_x, hi_x = (x - ww, x + cl) if inward > 0 else (x - cl, x + ww)
        xs_c = [lo_x + (hi_x - lo_x) * i / 30 for i in range(31)]
        upper = [(x0 + xx * sc, surf(xx)[0]) for xx in xs_c]
        lower = [(x0 + xx * sc, surf(xx)[1]) for xx in xs_c]
        d.polygon(upper + [(px, py + tc) for px, py in upper[::-1]], fill=(13, 148, 136))
        d.polygon(lower + [(px, py - tc) for px, py in lower[::-1]], fill=(13, 148, 136))
        xw = [x - ww + 2 * ww * i / 10 for i in range(11)]
        web = [(x0 + xx * sc, surf(xx)[0]) for xx in xw] + [(x0 + xx * sc, surf(xx)[1]) for xx in xw[::-1]]
        d.polygon(web, fill=(15, 118, 110))
    d.line(poly + [poly[0]], fill=(17, 94, 89), width=8, joint="curve")
    img = Image.alpha_composite(img, shadow(lay))
    return img


# full suite: composite wing planform
def icon_full():
    img = gradient_square((96, 165, 250), (29, 78, 216))
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    root_le, root_te = (110, 210), (110, 600)
    tip_le, tip_te = (900, 360), (900, 500)
    wing = [root_le, tip_le, tip_te, root_te]
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).polygon(wing, fill=255)
    bands = Image.new("RGBA", (S, S), (255, 255, 255, 255))
    bd = ImageDraw.Draw(bands)
    for k in range(-30, 30):
        if k % 2:
            x = k * 64
            bd.polygon([(x, 0), (x + 24, 0), (x + 24 - S, S), (x - S, S)], fill=(219, 234, 254))
    lay.paste(bands, (0, 0), m)
    d.line(wing + [wing[0]], fill=(30, 58, 138), width=10, joint="curve")
    for fr in (0.2, 0.65):
        a = (root_le[0], root_le[1] + fr * (root_te[1] - root_le[1]))
        b = (tip_le[0], tip_le[1] + fr * (tip_te[1] - tip_le[1]))
        d.line([a, b], fill=(37, 99, 235), width=18)
    img = Image.alpha_composite(img, shadow(lay))
    # badge: orange ply stack in a circle, bottom right
    badge = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(badge)
    g.ellipse([560, 560, 950, 950], fill=(255, 255, 255))
    g.ellipse([584, 584, 926, 926], fill=(234, 88, 12))
    for i, col in enumerate([(254, 215, 170), (255, 237, 213), (255, 255, 255)]):
        y = 835 - i * 72
        x0 = 650
        q = [(x0 + 70, y - 80), (x0 + 250, y - 80), (x0 + 180, y), (x0, y)]
        g.polygon([(x0, y), (x0 + 180, y), (x0 + 180, y + 20), (x0, y + 20)], fill=(124, 45, 18))
        g.polygon([(x0 + 180, y), (x0 + 250, y - 80), (x0 + 250, y - 60), (x0 + 180, y + 20)], fill=(154, 52, 18))
        g.polygon(q, fill=col)
        for k in range(1, 6):
            t = k / 6
            g.line([(x0 + 180 * t, y), (x0 + 70 + 180 * t, y - 80)], fill=(234, 88, 12), width=7)
        g.polygon(q, outline=(124, 45, 18), width=5)
    return Image.alpha_composite(img, shadow(badge, offset=(0, 10), blur=14, alpha=80))


ICONS = {  # edition -> (drawing function, .png in cwl/ui, .ico in packaging)
    "full": (icon_full, "app_icon", "app"),
    "laminate": (icon_laminate, "app_icon_laminate", "app_laminate"),
    "wing": (icon_wing, "app_icon_wing", "app_wing"),
}


def make_app_icons(root):
    root = Path(root)
    (root / "packaging").mkdir(exist_ok=True)
    for draw, png, ico in ICONS.values():
        img = draw().resize((256, 256), Image.LANCZOS)
        img.resize((64, 64), Image.LANCZOS).save(root / "cwl" / "ui" / f"{png}.png", optimize=True)
        img.save(root / "packaging" / f"{ico}.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                                           (128, 128), (256, 256)])
    print("Wrote the application icons (cwl/ui/app_icon*.png, packaging/app*.ico)")
