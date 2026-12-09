#!/usr/bin/env python3
"""Astral Age Sprint v2 — 'The Star-Catcher'.
Procedural 60s vertical video (1080x1920) rendered fresh in this session.
All visuals and audio are original, generated with PIL/numpy + ffmpeg.
8 shots x 7.5s; each still sampling point falls mid-shot.
"""
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 540, 960
FPS = 24
DUR = 60
NFRAMES = FPS * DUR
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
AUDIO_PATH = "/tmp/astral_age_v2_audio.wav"

rng_global = np.random.default_rng(20261209)


# ---------------------------------------------------------------- palette utils
def apply_palette(gray, stops):
    """Map 0..1 gray through color stops -> uint8 RGB array."""
    pos = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    out = np.zeros(gray.shape + (3,), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(gray, pos, cols[:, c])
    return out


def nebula(seed, stops, glows):
    """Smooth airbrushed nebula: blurred low-res noise + radial glows."""
    rng = np.random.default_rng(seed)
    small = rng.random((H // 6, W // 6)).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8))
    img = img.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(14))
    g = np.asarray(img).astype(np.float32) / 255.0
    # large soft cloud bands
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    band = 0.5 + 0.5 * np.sin((xx / W * 2.1 + yy / H * 1.3) * math.pi * 2 + seed)
    band = np.clip(band, 0, 1) ** 2
    g = np.clip(g * 0.75 + band * 0.35, 0, 1)
    rgb = apply_palette(g, stops)
    for (cx, cy, r, color, strength) in glows:
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
        fall = np.clip(1 - d, 0, 1) ** 2
        rgb += fall[..., None] * np.array(color, dtype=np.float32) * strength
    return np.clip(rgb, 0, 255).astype(np.uint8)


def add_stars(img, seed, n, bright=1.0):
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(n):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H)
        r = rng.uniform(0.6, 2.2)
        a = int(rng.uniform(90, 255) * bright)
        c = (255, 255, 255, a)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        if r > 1.6:
            d.line([x - r * 3, y, x + r * 3, y], fill=(255, 255, 255, a // 2), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=(255, 255, 255, a // 2), width=1)
    return img


def screen(base, layer):
    """Additive screen-ish composite of an RGBA layer onto an RGB image."""
    b = np.asarray(base).astype(np.float32)
    l = np.asarray(layer).astype(np.float32)
    a = (l[..., 3:4] / 255.0)
    out = np.clip(b + l[..., :3] * a, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def glow_circle(layer_draw, cx, cy, r, color, width=0):
    if width:
        layer_draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=width)
    else:
        layer_draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def star4(d, cx, cy, r, color):
    k = 0.22
    pts = [(cx, cy - r), (cx + k * r, cy - k * r), (cx + r, cy),
           (cx + k * r, cy + k * r), (cx, cy + r), (cx - k * r, cy + k * r),
           (cx - r, cy), (cx - k * r, cy - k * r)]
    d.polygon(pts, fill=color)


# ---------------------------------------------------------------- traveller
def draw_traveller(img, cx, fy, h, rim, robe, accent, pose="walk", t=0.0, seed=7,
                  dissolve=False):
    """Hooded traveller with crescent staff. fy = feet y, h = height px.
    Rim light + vertical robe gradation keep the traveller readable (no flat
    black silhouette); dissolve=True frays the hem into visible star particles.
    """
    rng = np.random.default_rng(seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)

    bob = math.sin(t * math.pi * 2) * h * 0.008
    fy = fy + bob

    # cloak polygon (hem frays into a zigzag when dissolving)
    def X(f): return cx + f * h
    def Y(f): return fy + f * h
    if dissolve:
        hem_pts = []
        for k in range(9):
            fx = 0.27 - k * (0.54 / 8)
            fyy = -0.13 if k % 2 == 1 else -0.01
            hem_pts.append((X(fx), Y(fyy)))
        cloak = [(X(-0.13), Y(-0.78)), (X(0.13), Y(-0.78)), (X(0.20), Y(-0.45))] \
            + hem_pts + [(X(-0.20), Y(-0.45))]
    else:
        cloak = [(X(-0.13), Y(-0.78)), (X(0.13), Y(-0.78)), (X(0.20), Y(-0.45)),
                 (X(0.27), Y(0)), (X(-0.27), Y(0)), (X(-0.20), Y(-0.45))]
    # rim light: slightly larger cloak behind + bright outline, blurred later
    rim_poly = [(x + 3, y) for (x, y) in cloak]
    gd.polygon(rim_poly, fill=rim + (160,))
    gd.line(cloak + [cloak[0]], fill=rim + (220,), width=5)
    d.polygon(cloak, fill=robe + (255,))
    # vertical gradation on the robe: robe colour at the shoulders warming
    # toward the accent at the hem, so the cloak is never flat black
    top_c = np.array(robe, dtype=np.float32)
    bot_c = np.clip(top_c * 0.45 + np.array(accent, dtype=np.float32) * 0.85, 0, 255)
    gy = np.linspace(0, 1, H)[:, None, None]
    grad_arr = top_c[None, None, :] * (1 - gy) + bot_c[None, None, :] * gy
    grad_arr = np.repeat(grad_arr, W, axis=1)
    grad_img = Image.fromarray(np.clip(grad_arr, 0, 255).astype(np.uint8)).convert("RGBA")
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(cloak, fill=200)
    layer.paste(grad_img, (0, 0), mask)
    # thin bright rim on both cloak edges (light-facing) so the silhouette
    # reads as a designed character even at small size
    d.line([(X(-0.13), Y(-0.78)), (X(-0.20), Y(-0.45)), (X(-0.27), Y(0))],
           fill=rim + (255,), width=3)
    d.line([(X(0.13), Y(-0.78)), (X(0.20), Y(-0.45)), (X(0.27), Y(0))],
           fill=rim + (255,), width=3)
    # robe star pattern
    for _ in range(14):
        fx = rng.uniform(-0.22, 0.22)
        fyf = rng.uniform(-0.72, -0.05)
        half = 0.13 + (abs(fyf + 0.78) / 0.78) * 0.14
        if abs(fx) > half:
            continue
        star4(d, X(fx), Y(fyf), rng.uniform(2.5, 5.5), accent + (200,))

    # hood + face
    hx, hy, hr = cx, Y(-0.86), 0.15 * h
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=robe + (255,))
    # rim light arc along the hood's lit edge
    d.arc([hx - hr, hy - hr, hx + hr, hy + hr], start=200, end=340,
          fill=rim + (255,), width=4)
    gd.arc([hx - hr, hy - hr, hx + hr, hy + hr], start=200, end=340,
           fill=rim + (200,), width=8)
    # face shadow
    fx, fyf = hx + 0.015 * h, hy + 0.01 * h
    d.ellipse([fx - 0.085 * h, fyf - 0.10 * h, fx + 0.085 * h, fyf + 0.10 * h],
              fill=(8, 6, 14, 255))
    # starlight glinting inside the hood: the face is never an empty void
    for (sfx, sfy, sr_) in ((-0.02, -0.055, 4.5), (0.055, 0.03, 3.5),
                           (-0.05, 0.045, 3.0), (0.02, -0.01, 2.5)):
        star4(d, hx + sfx * h, hy + sfy * h, sr_, (255, 240, 200, 235))
        gd.ellipse([hx + sfx * h - sr_ * 2, hy + sfy * h - sr_ * 2,
                    hx + sfx * h + sr_ * 2, hy + sfy * h + sr_ * 2],
                   fill=(255, 230, 170, 160))
    # face half-lit by warm glow
    gd.ellipse([fx - 0.07 * h, fyf - 0.08 * h, fx + 0.085 * h, fyf + 0.06 * h],
               fill=(255, 200, 120, 130))
    # glowing eyes (bright on main layer + glow)
    for ex in (-0.035, 0.05):
        er = max(4, int(h * 0.011))
        d.ellipse([hx + ex * h - er, hy - 0.02 * h - er // 2,
                   hx + ex * h + er, hy - 0.02 * h + er // 2],
                  fill=(255, 235, 180, 255))
        gd.ellipse([hx + ex * h - er * 2, hy - 0.02 * h - er,
                    hx + ex * h + er * 2, hy - 0.02 * h + er],
                   fill=(255, 230, 170, 255))

    # staff (right side) with crescent
    sx0, sy0 = X(0.30), Y(-0.02)
    sx1, sy1 = X(0.36), Y(-1.08)
    if pose in ("catch", "aloft"):
        sx1, sy1 = X(0.44), Y(-1.02)
    d.line([sx0, sy0, sx1, sy1], fill=(220, 200, 160, 255), width=max(3, int(h * 0.012)))
    # crescent: thick arc + orb
    cr = 0.075 * h
    gd.arc([sx1 - cr, sy1 - cr, sx1 + cr, sy1 + cr], start=200, end=20,
           fill=accent + (255,), width=max(4, int(h * 0.02)))
    d.arc([sx1 - cr, sy1 - cr, sx1 + cr, sy1 + cr], start=200, end=20,
          fill=(255, 250, 230, 255), width=max(3, int(h * 0.014)))
    glow_circle(gd, sx1, sy1, cr * 0.5, accent + (200,))

    # arm + hand star for catch / aloft poses
    if pose in ("catch", "aloft"):
        hand = (X(0.46), Y(-1.04)) if pose == "catch" else (X(0.40), Y(-1.18))
        d.line([X(0.10), Y(-0.70), hand[0], hand[1]], fill=robe + (255,),
               width=max(6, int(h * 0.05)))
        sr = 0.23 * h if pose == "catch" else 0.17 * h
        pulse = 1 + 0.12 * math.sin(t * math.pi * 4)
        gd.ellipse([hand[0] - sr * 2.4, hand[1] - sr * 2.4,
                    hand[0] + sr * 2.4, hand[1] + sr * 2.4], fill=accent + (110,))
        star4(gd, hand[0], hand[1], sr * pulse, (255, 240, 200, 255))
        star4(d, hand[0], hand[1], sr * 0.8 * pulse, (255, 250, 225, 255))
    elif pose == "kneel":
        d.line([X(0.10), Y(-0.55), X(0.42), Y(-0.30)], fill=robe + (255,),
               width=max(6, int(h * 0.05)))
    else:
        # hand resting on staff
        d.line([X(0.12), Y(-0.62), sx0 + 6, sy0 - 0.28 * h], fill=robe + (255,),
               width=max(6, int(h * 0.05)))

    glow = glow.filter(ImageFilter.GaussianBlur(6))
    img = screen(img, glow)
    img.paste(layer, (0, 0), layer)
    if dissolve:
        # lower third of the robe breaks into visible star particles:
        # bright 4-point stars + glowing dots scattered over the hem zone
        # and drifting below it, drawn ON TOP of the robe so the dissolve
        # reads clearly in the mid-shot still
        drng = np.random.default_rng(seed + 50)
        dlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(dlay)
        dg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dgd = ImageDraw.Draw(dg)
        for _ in range(64):
            px = cx + drng.uniform(-0.30, 0.30) * h
            py = fy + drng.uniform(-0.38, 0.06) * h
            r = drng.uniform(2.0, 7.0)
            col = (255, 210, 130, 235) if drng.random() < 0.6 else (255, 240, 210, 235)
            if drng.random() < 0.35:
                star4(dd, px, py, r * 1.6, col)
                star4(dgd, px, py, r * 3.0, (255, 200, 110, 130))
            else:
                dd.ellipse([px - r, py - r, px + r, py + r], fill=col)
                dgd.ellipse([px - r * 2, py - r * 2, px + r * 2, py + r * 2],
                            fill=(255, 200, 110, 120))
        dg = dg.filter(ImageFilter.GaussianBlur(4))
        img = screen(img, dg)
        img.paste(dlay, (0, 0), dlay)
    return img


def draw_sigil(img, cx, cy, r, color, angle_deg, t=0.0):
    """Glowing rotating sigil: concentric rings, ticks, inner triangle."""
    size = int(r * 2.6)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = size // 2
    col = color + (230,)
    d.ellipse([c - r, c - r, c + r, c + r], outline=col, width=4)
    d.ellipse([c - r * 0.78, c - r * 0.78, c + r * 0.78, c + r * 0.78],
              outline=color + (170,), width=3)
    for k in range(12):
        a = math.radians(k * 30)
        x0, y0 = c + math.cos(a) * r * 0.82, c + math.sin(a) * r * 0.82
        x1, y1 = c + math.cos(a) * r * 0.97, c + math.sin(a) * r * 0.97
        d.line([x0, y0, x1, y1], fill=col, width=3)
    tri = []
    for k in range(3):
        a = math.radians(k * 120 - 90)
        tri.append((c + math.cos(a) * r * 0.6, c + math.sin(a) * r * 0.6))
    d.polygon(tri, outline=col, width=3)
    d.ellipse([c - r * 0.14, c - r * 0.14, c + r * 0.14, c + r * 0.14],
              fill=color + (255,))
    layer = layer.rotate(angle_deg + t * 18, resample=Image.BICUBIC, center=(c, c))
    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    full.paste(layer, (int(cx - size / 2), int(cy - size / 2)), layer)
    glow = full.filter(ImageFilter.GaussianBlur(10))
    img = screen(img, glow)
    img.paste(full, (0, 0), full)
    return img


def draw_galaxy_spiral(img, cx, cy, r, color, t=0.0):
    """Spiral galaxy + constellation map: two logarithmic arms of stars
    winding into a bright core, with thin constellation lines joining the
    brightest stars. Deliberately NOT a ring-and-triangle sigil."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    # bright core
    gd.ellipse([cx - r * 0.30, cy - r * 0.30, cx + r * 0.30, cy + r * 0.30],
               fill=color + (170,))
    d.ellipse([cx - r * 0.13, cy - r * 0.13, cx + r * 0.13, cy + r * 0.13],
              fill=(255, 250, 240, 255))
    # two spiral arms: dots shrink and fade as they wind outward
    bright = []
    for arm in (0, 1):
        for k in range(34):
            f = k / 34
            a = math.radians(arm * 180 + f * 300 + t * 40)
            rr = r * (0.16 + 0.85 * f)
            x = cx + math.cos(a) * rr
            y = cy + math.sin(a) * rr * 0.62
            sz = 7.5 * (1 - f * 0.7)
            alpha = int(240 * (1 - f * 0.55))
            col = color + (alpha,) if k % 3 else (255, 255, 255, alpha)
            if k % 5 == 0 and f > 0.15:
                bright.append((x, y))
            if k % 4 == 0:
                star4(d, x, y, sz, col)
            else:
                d.ellipse([x - sz / 2, y - sz / 2, x + sz / 2, y + sz / 2], fill=col)
            gd.ellipse([x - sz, y - sz, x + sz, y + sz], fill=color + (70,))
    # constellation lines joining the brightest arm stars
    for k in range(len(bright) - 1):
        d.line([bright[k], bright[k + 1]], fill=(255, 255, 255, 150), width=2)
    for (x, y) in bright:
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 255, 255, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(8))
    img = screen(img, glow)
    img.paste(layer, (0, 0), layer)
    return img


def vignette(img):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    v = np.clip(1 - 0.28 * np.clip(d - 0.55, 0, 1) ** 2, 0, 1)
    arr = np.asarray(img).astype(np.float32) * v[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- shots
# Each shot: base nebula + per-frame overlay. t in [0,1] within the shot.
SHOTS = []

DARK = (6, 8, 18)
TEAL = [(0.0, (3, 16, 24)), (0.45, (8, 52, 62)), (0.75, (24, 100, 100)), (1.0, (255, 205, 120))]
MAGENTA = [(0.0, (10, 4, 26)), (0.5, (70, 16, 90)), (0.8, (170, 40, 130)), (1.0, (255, 150, 200))]
BLUE = [(0.0, (2, 6, 26)), (0.5, (10, 30, 80)), (0.8, (40, 90, 170)), (1.0, (220, 235, 255))]
VIOLET = [(0.0, (12, 6, 30)), (0.5, (50, 22, 95)), (0.8, (110, 60, 170)), (1.0, (140, 230, 220))]
AMBER = [(0.0, (20, 10, 6)), (0.5, (80, 42, 14)), (0.8, (170, 100, 30)), (1.0, (255, 200, 110))]
NEON = [(0.0, (14, 4, 32)), (0.5, (70, 16, 120)), (0.8, (160, 40, 190)), (1.0, (255, 120, 220))]
CYAN = [(0.0, (4, 12, 22)), (0.5, (10, 50, 70)), (0.8, (30, 130, 150)), (1.0, (220, 245, 255))]
GOLD = [(0.0, (22, 10, 8)), (0.5, (90, 50, 20)), (0.8, (190, 120, 40)), (1.0, (255, 220, 150))]


def shot_base(seed, stops, glows, nstars):
    arr = nebula(seed, stops, glows)
    img = Image.fromarray(arr)
    img = add_stars(img, seed + 100, nstars)
    return img


def zoom(img, t, z0=1.0, z1=1.07, px=0.5, py=0.5):
    s = z0 + (z1 - z0) * t
    cw, ch = int(W / s), int(H / s)
    cx, cy = int(W * px), int(H * py)
    box = (max(0, cx - cw // 2), max(0, cy - ch // 2),
           min(W, cx + cw // 2), min(H, cy + ch // 2))
    crop = img.crop(box)
    return crop.resize((W, H), Image.LANCZOS)


def particles(img, rng_seed, n, t, color, area=None, drift=60):
    rng = np.random.default_rng(rng_seed)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, y0, x1, y1 = area or (0, 0, W, H)
    for _ in range(n):
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        ph = rng.uniform(0, math.pi * 2)
        sp = rng.uniform(0.3, 1.0)
        yy = y - t * drift * sp
        a = int(120 + 120 * math.sin(ph + t * math.pi * 4 * sp))
        r = rng.uniform(1.0, 3.0)
        d.ellipse([x - r, yy - r, x + r, yy + r], fill=color + (max(0, a),))
    glow = layer.filter(ImageFilter.GaussianBlur(2))
    return screen(img, glow)


def frame_shot(idx, t):
    """Return one PIL frame for shot idx at local time t in [0,1]."""
    if idx == 0:
        # HOOK: teal-gold close-up, traveller catches a falling star
        img = zoom(SHOTS[0], t, 1.02, 1.10, 0.5, 0.55)
        img = particles(img, 11, 40, t, (255, 220, 150), (0, 0, W, H // 2), 40)
        img = draw_traveller(img, W * 0.42, H * 0.92, 560, (255, 205, 120),
                             (16, 26, 34), (255, 205, 120), "catch", t, seed=3)
        img = draw_sigil(img, W * 0.80, H * 0.20, 90, (120, 230, 210), 20, t)
        return vignette(img)
    if idx == 1:
        # MAGENTA-CHROME: chrome bridge toward giant sigil
        img = zoom(SHOTS[1], t, 1.0, 1.06, 0.5, 0.45)
        d = ImageDraw.Draw(img, "RGBA")
        # chrome bridge: diagonal reflective band
        d.polygon([(0, H * 0.98), (W, H * 0.72), (W, H * 0.80), (0, H)], fill=(200, 205, 220, 255))
        d.polygon([(0, H * 0.98), (W, H * 0.72), (W, H * 0.75), (0, H * 0.99)],
                  fill=(255, 255, 255, 120))
        d.line([(0, H * 0.86), (W, H * 0.68)], fill=(255, 120, 200, 200), width=3)
        img = draw_sigil(img, W * 0.5, H * 0.30, 150, (255, 90, 190), 0, t)
        img = draw_traveller(img, W * 0.5, H * 0.86, 300, (255, 120, 200),
                             (30, 10, 40), (255, 150, 210), "walk", t, seed=5)
        return vignette(img)
    if idx == 2:
        # DEEP BLUE: low angle, comet pierces planet ring behind traveller
        img = zoom(SHOTS[2], t, 1.0, 1.05, 0.5, 0.6)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        # planet + ring top
        d.ellipse([W * 0.08, -H * 0.16, W * 0.92, H * 0.28], fill=(30, 60, 130, 255))
        d.ellipse([W * 0.02, H * 0.02, W * 0.98, H * 0.14], outline=(160, 200, 255, 220), width=6)
        d.ellipse([W * 0.02, H * 0.02, W * 0.98, H * 0.14], outline=(255, 255, 255, 120), width=2)
        # comet
        cxp = W * (0.08 + 0.84 * t)
        cyp = H * (0.30 - 0.14 * t)
        for k in range(14):
            kk = k / 14
            d.ellipse([cxp - kk * 130 - 6, cyp + kk * 60 - 6,
                       cxp - kk * 130 + 6, cyp + kk * 60 + 6],
                      fill=(255, 255, 255, int(220 * (1 - kk))))
        d.ellipse([cxp - 12, cyp - 12, cxp + 12, cyp + 12], fill=(255, 255, 255, 255))
        glow = layer.filter(ImageFilter.GaussianBlur(4))
        img = screen(img, glow)
        img.paste(layer, (0, 0), layer)
        img = draw_traveller(img, W * 0.5, H * 0.94, 430, (170, 210, 255),
                             (10, 16, 36), (180, 215, 255), "raise", t, seed=9)
        return vignette(img)
    if idx == 3:
        # LIVING MOMENT: giant crystal blooms open, petals of light
        img = zoom(SHOTS[3], t, 1.0, 1.08, 0.5, 0.55)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        cx, cy = W * 0.5, H * 0.52
        # blooming petals: lens shapes radiating, length grows with t
        for k in range(6):
            a = math.radians(k * 60 - 90 + t * 25)
            L = (0.25 + 0.55 * t) * H * 0.36
            wdt = 0.05 * H
            tip = (cx + math.cos(a) * L, cy + math.sin(a) * L * 0.8)
            perp = (math.cos(a + math.pi / 2) * wdt, math.sin(a + math.pi / 2) * wdt * 0.8)
            base = (cx, cy)
            pts = [base, (tip[0] + perp[0] * 0.4, tip[1] + perp[1] * 0.4),
                   tip, (tip[0] - perp[0] * 0.4, tip[1] - perp[1] * 0.4)]
            d.polygon(pts, fill=(150, 235, 220, 170))
            d.line([base, tip], fill=(255, 255, 255, 220), width=3)
        # crystal cluster
        crys = [(cx - 26, cy + 40), (cx - 40, cy - 60), (cx, cy - 195), (cx + 40, cy - 60),
                (cx + 26, cy + 40)]
        d.polygon(crys, fill=(190, 240, 235, 255))
        d.polygon([(cx - 14, cy + 30), (cx - 20, cy - 50), (cx, cy - 165), (cx + 20, cy - 50),
                   (cx + 14, cy + 30)], fill=(255, 255, 255, 200))
        glow = layer.filter(ImageFilter.GaussianBlur(8))
        img = screen(img, glow)
        img.paste(layer, (0, 0), layer)
        img = draw_traveller(img, W * 0.5, H * 0.93, 330, (150, 235, 220),
                             (18, 22, 44), (150, 235, 220), "kneel", t, seed=13)
        return vignette(img)
    if idx == 4:
        # GOLD-AMBER: robe dissolves into nebula, golden vista
        img = zoom(SHOTS[4], t, 1.0, 1.06, 0.5, 0.5)
        img = particles(img, 21, 170, t, (255, 200, 110), (W * 0.15, H * 0.45, W * 0.85, H), 150)
        img = draw_traveller(img, W * 0.5, H * 0.90, 380, (255, 200, 110),
                             (34, 22, 12), (255, 200, 110), "walk", t, seed=17,
                             dissolve=True)
        # golden glow rising from hem
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(layer)
        gd.ellipse([W * 0.28, H * (0.62 - 0.08 * t), W * 0.72, H * 0.95],
                   fill=(255, 190, 90, int(60 + 50 * t)))
        glow = layer.filter(ImageFilter.GaussianBlur(24))
        img = screen(img, glow)
        return vignette(img)
    if idx == 5:
        # VIOLET-NEON: a spiral galaxy + constellation map ignites above
        # the traveller (motif differs from shot 2's ring sigil on purpose)
        img = zoom(SHOTS[5], t, 1.0, 1.05, 0.5, 0.5)
        img = draw_galaxy_spiral(img, W * 0.5, H * 0.36, 200, (255, 110, 230), t)
        # spiral stars
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for k in range(26):
            a = math.radians(k * 137 + t * 220)
            r = 60 + k * 7
            x = W * 0.5 + math.cos(a) * r
            y = H * 0.42 + math.sin(a) * r * 1.4
            star4(d, x, y, 7 + (k % 4), (255, 150, 240, 220))
        glow = layer.filter(ImageFilter.GaussianBlur(3))
        img = screen(img, glow)
        img = draw_traveller(img, W * 0.5, H * 0.92, 360, (255, 110, 230),
                             (24, 10, 40), (255, 150, 240), "walk", t, seed=23)
        return vignette(img)
    if idx == 6:
        # CYAN-CHROME: chrome gate opens, light pours out
        img = zoom(SHOTS[6], t, 1.0, 1.04, 0.5, 0.5)
        gap = 0.10 + 0.22 * t  # half-gap fraction of W
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        # light beam from the gap
        d.rectangle([W * (0.5 - gap), 0, W * (0.5 + gap), H], fill=(190, 240, 255, 150))
        # chrome monoliths
        for side in (-1, 1):
            x0 = W * 0.5 + side * gap * W - (W * 0.16 if side < 0 else 0)
            x1 = x0 + W * 0.16
            d.rectangle([x0, H * 0.08, x1, H * 0.95], fill=(190, 200, 215, 255))
            d.rectangle([x0 + W * 0.05, H * 0.08, x0 + W * 0.08, H * 0.95],
                        fill=(255, 255, 255, 200))
            d.line([x0, H * 0.08, x1, H * 0.08], fill=(140, 240, 255, 255), width=4)
        glow = layer.filter(ImageFilter.GaussianBlur(3))
        img = screen(img, glow)
        img.paste(layer, (0, 0), layer)
        img = draw_traveller(img, W * 0.5, H * 0.94, 330, (140, 240, 255),
                             (12, 20, 30), (150, 240, 255), "walk", t, seed=29)
        return vignette(img)
    # idx == 7: FINALE: radiant traveller holds the star aloft, sigil halo
    img = zoom(SHOTS[7], t, 1.02, 1.09, 0.5, 0.5)
    img = draw_sigil(img, W * 0.5, H * 0.30, 170, (255, 210, 130), 10, t)
    img = particles(img, 31, 70, t, (255, 220, 150), (0, 0, W, H), 50)
    img = draw_traveller(img, W * 0.5, H * 0.94, 520, (255, 220, 150),
                         (30, 20, 12), (255, 215, 130), "aloft", t, seed=37)
    return vignette(img)


# ---------------------------------------------------------------- audio
def make_audio():
    sr = 44100
    n = sr * DUR
    t = np.arange(n) / sr
    # slow pad: Am - F - C - G roots, one chord per 15s
    chords = [(110.0, 130.81, 164.81, 220.0),
              (87.31, 130.81, 174.61, 220.0),
              (130.81, 164.81, 196.0, 261.63),
              (98.0, 146.83, 196.0, 246.94)]
    sig = np.zeros(n, dtype=np.float32)
    for i, ch in enumerate(chords):
        s0, s1 = i * 15 * sr, min(n, (i + 1) * 15 * sr)
        seg = np.arange(s1 - s0) / sr
        env = np.minimum(1, seg / 3.0) * np.minimum(1, (15 - seg) / 3.0)
        env = np.clip(env, 0, 1)
        for f in ch:
            sig[s0:s1] += 0.10 * np.sin(2 * np.pi * f * t[s0:s1])
            sig[s0:s1] += 0.05 * np.sin(2 * np.pi * f * 2 * t[s0:s1] + 0.7)
        sig[s0:s1] *= env
    # sparkle arpeggio every 2s
    for k in range(30):
        f = [880, 1046.5, 1318.5, 1568][k % 4] * (1 if k % 8 < 4 else 0.5)
        s0 = int(k * 2 * sr)
        L = int(1.6 * sr)
        seg = np.arange(L) / sr
        sig[s0:s0 + L] += 0.12 * np.exp(-seg * 2.5) * np.sin(2 * np.pi * f * seg)
    # gentle fade out
    sig *= np.clip(np.minimum(1, t / 0.5) * np.minimum(1, (DUR - t) / 2.0), 0, 1)
    sig = np.clip(sig, -0.9, 0.9)
    stereo = np.stack([sig, sig], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(AUDIO_PATH, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print("audio written", AUDIO_PATH)


# ---------------------------------------------------------------- main
def main():
    global SHOTS
    print("building shot bases...")
    SHOTS = [
        shot_base(101, TEAL, [(W * 0.42, H * 0.25, 260, (255, 200, 110), 0.55),
                              (W * 0.8, H * 0.2, 200, (40, 180, 170), 0.5)], 130),
        shot_base(102, MAGENTA, [(W * 0.5, H * 0.28, 300, (255, 90, 190), 0.6),
                                 (W * 0.15, H * 0.75, 220, (120, 40, 160), 0.5)], 120),
        shot_base(103, BLUE, [(W * 0.5, H * 0.12, 320, (120, 170, 255), 0.6),
                              (W * 0.85, H * 0.6, 220, (40, 90, 170), 0.5)], 150),
        shot_base(104, VIOLET, [(W * 0.5, H * 0.52, 280, (150, 235, 220), 0.65),
                                (W * 0.2, H * 0.15, 220, (110, 60, 170), 0.5)], 120),
        shot_base(105, AMBER, [(W * 0.5, H * 0.4, 320, (255, 190, 90), 0.6),
                               (W * 0.85, H * 0.8, 220, (200, 120, 40), 0.5)], 130),
        shot_base(106, NEON, [(W * 0.5, H * 0.38, 300, (255, 110, 230), 0.6),
                              (W * 0.15, H * 0.8, 220, (120, 40, 190), 0.5)], 140),
        shot_base(107, CYAN, [(W * 0.5, H * 0.45, 300, (190, 240, 255), 0.6),
                              (W * 0.8, H * 0.15, 220, (40, 140, 160), 0.5)], 130),
        shot_base(108, GOLD, [(W * 0.5, H * 0.30, 340, (255, 215, 130), 0.65),
                              (W * 0.2, H * 0.75, 240, (200, 120, 50), 0.5)], 150),
    ]
    make_audio()
    out_path = os.path.join(OUT_DIR, "video.mp4")
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", AUDIO_PATH,
           "-vf", "scale=1080:1920:flags=lanczos",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-c:a", "aac", "-b:a", "128k",
           "-shortest", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in range(NFRAMES):
        shot = f // (FPS * 60 // 8)
        local = (f % (FPS * 60 // 8)) / (FPS * 60 // 8)
        frame = frame_shot(shot, local)
        proc.stdin.write(np.asarray(frame, dtype=np.uint8).tobytes())
        if f % 240 == 0:
            print(f"frame {f}/{NFRAMES} shot {shot}")
    proc.stdin.close()
    proc.wait()
    print("done, rc =", proc.returncode, out_path)


if __name__ == "__main__":
    main()
