#!/usr/bin/env python3
"""ASTRAL AGE — pilot for an 80s New Age space magic fantasy series.

Generates video.mp4 (1080x1920, 24 fps, 45 s) entirely from original
procedural art: no borrowed footage, art, music or characters. Every frame
is drawn with PIL + numpy (sky gradients, nebula clouds, starfields, a
ringed planet, crystal ridges, and an original hooded traveller character),
and the soundtrack is synthesized from sine oscillators.

Run:  python3 generate_video.py
Out:  video.mp4  (plus audio.wav as an intermediate, removed afterwards)
"""
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 24
DUR = 45.0
NFRAMES = int(FPS * DUR)  # 1080
OUT = "video.mp4"
AUDIO = "audio.wav"

rng = random.Random(1987)
np_rng = np.random.default_rng(1987)

FONT_BIG = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# ---------------------------------------------------------------- helpers
def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(v)))


def vgrad(w, h, stops):
    """Vertical gradient. stops: list of (pos 0..1, (r,g,b))."""
    arr = np.zeros((h, w, 3), dtype=np.float32)
    ys = np.linspace(0, 1, h)
    for ch in range(3):
        xs = [s[0] for s in stops]
        ys_c = [s[1][ch] for s in stops]
        arr[:, :, ch] = np.interp(ys, xs, ys_c)[:, None]
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def nebula_layer(w, h, blobs, colors, blur=26):
    """Soft glowing nebula clouds: random blobs on a small canvas, blurred."""
    small = Image.new("RGB", (w // 4, h // 4), (0, 0, 0))
    d = ImageDraw.Draw(small, "RGBA")
    for _ in range(blobs):
        x = rng.uniform(0, small.width)
        y = rng.uniform(0, small.height)
        r = rng.uniform(18, 70)
        c = colors[rng.randrange(len(colors))]
        a = rng.randint(28, 70)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c + (a,))
    small = small.filter(ImageFilter.GaussianBlur(blur))
    return small.resize((w, h), Image.LANCZOS)


def star_layer(w, h, count, bright=255, dim=140):
    """Two star layers are baked separately so they can twinkle by blending."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for _ in range(count):
        x = rng.uniform(0, w)
        y = rng.uniform(0, h)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        b = rng.randint(dim, bright)
        tint = rng.choice([(255, 255, 255), (200, 225, 255), (255, 235, 200)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=tint + (b,))
    # a few cross flares
    for _ in range(14):
        x = rng.uniform(60, w - 60)
        y = rng.uniform(60, h - 300)
        L = rng.uniform(8, 22)
        b = rng.randint(120, 200)
        d.line([x - L, y, x + L, y], fill=(255, 255, 255, b), width=1)
        d.line([x, y - L, x, y + L], fill=(255, 255, 255, b), width=1)
    return img


def glow_disc(size, color, core=255):
    """Radial glow sprite (RGBA), bright core fading to transparent."""
    s = size
    yy, xx = np.mgrid[0:s, 0:s]
    cx = cy = s / 2
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / (s / 2)
    alpha = np.clip(1 - dist, 0, 1) ** 2.2 * core
    arr = np.zeros((s, s, 4), dtype=np.uint8)
    arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = color
    arr[:, :, 3] = alpha.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def ringed_planet(size=860):
    """A banded ringed planet with atmosphere glow, on a transparent canvas."""
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = s // 2
    r = int(s * 0.30)
    # atmosphere glow behind
    glow = glow_disc(s, (255, 150, 120), 90)
    img.alpha_composite(glow)
    # planet disc with horizontal bands
    mask = Image.new("L", (s, s), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    bands = Image.new("RGB", (s, s), (0, 0, 0))
    bd = ImageDraw.Draw(bands)
    palette = [
        (232, 150, 110), (196, 96, 120), (150, 80, 140),
        (226, 178, 120), (120, 70, 130), (240, 200, 140),
        (180, 90, 130), (210, 140, 110),
    ]
    y = cy - r
    i = 0
    while y < cy + r:
        bh = rng.randint(14, 42)
        bd.rectangle([cx - r, y, cx + r, y + bh], fill=palette[i % len(palette)])
        y += bh
        i += 1
    # soft shading: darker lower half
    shade = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(10, 6, 40, 90))
    bands.paste(Image.new("RGB", (s, s), (10, 6, 40)),
                (0, cy + int(r * 0.25)), shade)
    img.paste(bands, (0, 0), mask)
    # terminator shadow (night side, lower-left)
    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shadow)
    shd.ellipse([cx - r - int(r * 0.55), cy - int(r * 0.35),
                 cx + r - int(r * 0.35), cy + r + int(r * 0.35)],
                fill=(8, 5, 32, 150))
    shadow.putalpha(Image.composite(shadow.split()[3], Image.new("L", (s, s), 0), mask))
    img.alpha_composite(shadow)
    # ring: tilted ellipse band, drawn behind-front trick (back half first)
    ring = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rx, ry = int(r * 1.85), int(r * 0.42)
    rd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
               outline=(255, 214, 150, 210), width=10)
    rd.ellipse([cx - int(rx * 0.86), cy - int(ry * 0.86),
                cx + int(rx * 0.86), cy + int(ry * 0.86)],
               outline=(255, 190, 140, 160), width=6)
    ring = ring.rotate(-14, resample=Image.BICUBIC, center=(cx, cy))
    img.alpha_composite(ring)
    return img


def ridge_poly(w, h, base_y, jag, seed=7):
    """Jagged mountain / crystal ridge silhouette across the bottom."""
    r = random.Random(seed)
    pts = [(0, h), (0, base_y + r.randint(-30, 30))]
    x = 0
    while x < w:
        x += r.randint(60, 170)
        pts.append((min(x, w), base_y + r.randint(-jag, jag)))
    pts.append((w, h))
    return pts


def crystal(img, x, y, hgt, color, glow_a=110):
    """One faceted glowing crystal, base at (x, y), height hgt."""
    wdt = hgt * 0.42
    # glow behind
    g = glow_disc(int(hgt * 1.6), color, glow_a)
    img.alpha_composite(g, (int(x - g.width / 2), int(y - hgt - int(g.height * 0.28))))
    d = ImageDraw.Draw(img, "RGBA")
    tip = (x, y - hgt)
    left = (x - wdt / 2, y)
    right = (x + wdt / 2, y)
    mid = (x + wdt * 0.12, y - hgt * 0.55)
    d.polygon([tip, mid, right], fill=color + (235,))
    d.polygon([tip, left, mid], fill=tuple(clamp(c * 0.55) for c in color) + (235,))
    d.polygon([left, mid, right], fill=tuple(clamp(c * 0.8) for c in color) + (220,))
    d.line([tip, (x, y)], fill=(255, 255, 255, 220), width=2)
    return img

# ---------------------------------------------------------------- traveller
def traveller_sprite(scale=1.0, staff_raised=False, eye_color=(120, 240, 255)):
    """Original hooded traveller, drawn on a transparent canvas.

    Cloak + hood + face shadow + glowing eyes + staff with orb.
    Returns RGBA image about 460*scale wide, 980*scale tall.
    """
    sw, sh = int(460 * scale), int(980 * scale)
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    cx = sw // 2
    # soft aura behind the figure
    aura = glow_disc(int(700 * scale), (150, 90, 255), 46)
    img.alpha_composite(aura, (int(cx - aura.width / 2), int(sh * 0.10)))
    # --- staff (behind cloak edge) ---
    if staff_raised:
        sx0, sy0 = cx + int(150 * scale), int(sh * 0.98)
        sx1, sy1 = cx + int(120 * scale), int(sh * 0.10)
    else:
        sx0, sy0 = cx + int(150 * scale), int(sh * 0.98)
        sx1, sy1 = cx + int(150 * scale), int(sh * 0.30)
    d.line([sx0, sy0, sx1, sy1], fill=(70, 45, 110, 255), width=int(10 * scale))
    # staff orb + glow
    orb = glow_disc(int(150 * scale), (255, 214, 120), 255)
    img.alpha_composite(orb, (int(sx1 - orb.width / 2), int(sy1 - orb.height / 2)))
    d.ellipse([sx1 - int(16 * scale), sy1 - int(16 * scale),
               sx1 + int(16 * scale), sy1 + int(16 * scale)],
              fill=(255, 240, 190, 255))
    # --- cloak ---
    hem_y = int(sh * 0.97)
    sh_y = int(sh * 0.24)
    hem_w = int(190 * scale)
    sh_w = int(95 * scale)
    hem = []
    for i in range(9):
        t = i / 8
        x = cx - hem_w + t * 2 * hem_w
        y = hem_y - (abs(math.sin(t * math.pi * 3)) * 26 * scale if i % 2 else 0)
        hem.append((x, y))
    cloak = ([(cx - sh_w, sh_y), (cx + sh_w, sh_y)] + list(reversed(hem)))
    d.polygon(cloak, fill=(18, 10, 44, 255))
    # violet rim light on the cloak's left edge
    d.line([(cx - sh_w, sh_y), (cx - hem_w, hem_y)],
           fill=(170, 120, 255, 220), width=int(5 * scale))
    # cloak fold lines
    for dx in (-60, 0, 60):
        d.line([(cx + dx * scale, sh_y + 40 * scale),
                (cx + dx * 1.6 * scale, hem_y - 30 * scale)],
               fill=(60, 35, 110, 160), width=int(3 * scale))
    # --- hood ---
    hy = int(sh * 0.16)
    hr = int(105 * scale)
    d.ellipse([cx - hr, hy - hr, cx + hr, hy + hr], fill=(24, 14, 54, 255))
    d.ellipse([cx - hr, hy - hr, cx + hr, hy + hr],
              outline=(150, 100, 255, 180), width=int(4 * scale))
    # face shadow
    fx, fy = cx, hy + int(18 * scale)
    d.ellipse([fx - int(58 * scale), fy - int(48 * scale),
               fx + int(58 * scale), fy + int(52 * scale)],
              fill=(4, 2, 12, 255))
    # glowing eyes
    for ex in (-24, 24):
        exx = fx + int(ex * scale)
        d.ellipse([exx - int(9 * scale), fy - int(6 * scale),
                   exx + int(9 * scale), fy + int(6 * scale)],
                  fill=eye_color + (255,))
        eg = glow_disc(int(44 * scale), eye_color, 170)
        img.alpha_composite(eg, (int(exx - eg.width / 2), int(fy - eg.height / 2)))
    # raised arm hint (when staff is up, a sleeve reaches for it)
    if staff_raised:
        d.line([(cx + int(60 * scale), int(sh * 0.34)),
                (sx1 - int(10 * scale), int(sh * 0.30))],
               fill=(18, 10, 44, 255), width=int(26 * scale))
    return img


def sigil_sprite(size=720):
    """Rotating rune circle: concentric rings, ticks, inner star."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    c = size // 2
    gold = (255, 214, 130, 235)
    faint = (255, 214, 130, 120)
    d.ellipse([c - 330, c - 330, c + 330, c + 330], outline=gold, width=9)
    d.ellipse([c - 290, c - 290, c + 290, c + 290], outline=faint, width=4)
    d.ellipse([c - 150, c - 150, c + 150, c + 150], outline=gold, width=6)
    for i in range(36):
        a = math.radians(i * 10)
        r0, r1 = 296, 326 if i % 3 == 0 else 312
        d.line([c + r0 * math.cos(a), c + r0 * math.sin(a),
                c + r1 * math.cos(a), c + r1 * math.sin(a)],
               fill=gold, width=3 if i % 3 == 0 else 2)
    # inner 8-point star
    pts = []
    for i in range(16):
        a = math.radians(i * 22.5 - 90)
        r = 150 if i % 2 == 0 else 62
        pts.append((c + r * math.cos(a), c + r * math.sin(a)))
    d.polygon(pts, outline=(255, 240, 190, 230), width=4)
    # rune blocks on the ring
    for i in range(12):
        a = math.radians(i * 30 + 15)
        x, y = c + 215 * math.cos(a), c + 215 * math.sin(a)
        d.rectangle([x - 12, y - 18, x + 12, y + 18], outline=faint, width=3)
    return img


def portal_sprite(size=900):
    """Swirling star-gate: spiral dots + broken arcs, gold/cyan."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    c = size // 2
    # spiral of dots
    for k in range(240):
        t = k / 240
        a = t * math.pi * 7
        r = 40 + t * 380
        x = c + r * math.cos(a)
        y = c + r * math.sin(a)
        col = (255, 214, 130) if k % 3 else (120, 240, 255)
        al = int(lerp(90, 255, t))
        rad = 2 + int(t * 5)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col + (al,))
    for rr, col, wd in ((330, (255, 214, 130, 220), 5),
                        (250, (120, 240, 255, 200), 4),
                        (170, (255, 150, 220, 200), 4)):
        d.arc([c - rr, c - rr, c + rr, c + rr], start=20, end=300,
              fill=col, width=wd)
    return img


def chrome_shape(size, kind="octa"):
    """Small floating chrome geometry with a bright facet and dark facet."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    c = size // 2
    if kind == "octa":
        top = (c, 8)
        bot = (c, size - 8)
        left, right = (8, c), (size - 8, c)
        d.polygon([top, right, bot], fill=(190, 200, 230, 255))
        d.polygon([top, bot, left], fill=(70, 80, 130, 255))
        d.polygon([top, right, left], fill=(235, 240, 255, 255))
        d.line([top, right, bot, left, top], fill=(255, 255, 255, 255), width=2)
    else:  # tetra
        d.polygon([(c, 8), (size - 8, size - 8), (8, size - 8)],
                  fill=(200, 210, 240, 255))
        d.polygon([(c, 8), (c, size - 8), (8, size - 8)],
                  fill=(80, 90, 150, 255))
        d.line([(c, 8), (size - 8, size - 8), (8, size - 8), (c, 8)],
               fill=(255, 255, 255, 255), width=2)
    return img


# ---------------------------------------------------------------- shot bases
def make_sky(top=(10, 6, 32), mid=(58, 18, 88), low=(150, 50, 110)):
    base = vgrad(W, H, [(0.0, top), (0.55, mid), (1.0, low)])
    neb = nebula_layer(W, H, 26,
                       [(255, 90, 180), (90, 200, 255), (170, 90, 255),
                        (255, 140, 90)])
    out = Image.blend(base, Image.blend(base, neb, 0.85), 0.75)
    return out.convert("RGB")


def make_vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    dist = np.sqrt(dx ** 2 + dy ** 2)
    alpha = np.clip((dist - 0.62) * 220, 0, 110).astype(np.uint8)
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    arr[:, :, 3] = alpha
    return Image.fromarray(arr, "RGBA")


def make_grain_frames(n=3):
    frames = []
    for _ in range(n):
        noise = np_rng.integers(0, 26, size=(H, W), dtype=np.uint8)
        arr = np.zeros((H, W, 4), dtype=np.uint8)
        arr[:, :, 0] = 255
        arr[:, :, 1] = 255
        arr[:, :, 2] = 255
        arr[:, :, 3] = noise
        frames.append(Image.fromarray(arr, "RGBA"))
    return frames

# ---------------------------------------------------------------- shots
# Pre-baked assets (built once, reused every frame)
SKY = make_sky()
STARS_A = star_layer(W, H, 700)
STARS_B = star_layer(W, H, 500)
PLANET = ringed_planet(860)
VIGNETTE = make_vignette()
GRAINS = make_grain_frames(3)
TRAV_DOWN = traveller_sprite(1.0, staff_raised=False)
TRAV_UP = traveller_sprite(1.0, staff_raised=True)
TRAV_BIG = traveller_sprite(1.18, staff_raised=False)   # close-up
SIGIL = sigil_sprite(720)
PORTAL = portal_sprite(900)
CHROME = [chrome_shape(150, "octa"), chrome_shape(110, "tetra"),
          chrome_shape(190, "octa")]
GLOW_GOLD = glow_disc(420, (255, 214, 130), 200)
GLOW_CYAN = glow_disc(420, (120, 240, 255), 200)

RIDGE = ridge_poly(W, H, base_y=1560, jag=90, seed=7)
RIDGE_FAR = ridge_poly(W, H, base_y=1420, jag=55, seed=21)


def base_frame(planet_xy=None, planet_scale=1.0):
    """Sky + stars + planet, no ground. Returns RGBA."""
    frame = SKY.convert("RGBA")
    if planet_xy is not None:
        pw = int(PLANET.width * planet_scale)
        ph = int(PLANET.height * planet_scale)
        pl = PLANET.resize((pw, ph), Image.LANCZOS)
        frame.alpha_composite(pl, (planet_xy[0] - pw // 2,
                                   planet_xy[1] - ph // 2))
    return frame


def twinkle(frame, t):
    a = 0.5 + 0.5 * math.sin(t * 1.7)
    stars = Image.blend(STARS_A, STARS_B, a)
    frame.alpha_composite(stars)
    return frame


def ground(frame, ridge, fill=(8, 5, 24), rim=(120, 80, 220)):
    d = ImageDraw.Draw(frame, "RGBA")
    d.polygon(ridge, fill=fill + (255,))
    d.line(ridge[1:-1], fill=rim + (140,), width=3)
    return frame


def crystals_row(frame, t, specs):
    for (x, y, hgt, col, ph) in specs:
        pulse = 0.75 + 0.25 * math.sin(t * 1.3 + ph)
        c2 = tuple(clamp(c * pulse) for c in col)
        crystal(frame, x, y, hgt, c2)
    return frame


def traveller(frame, sprite, x, y, bob_t, sway=6):
    bob = int(math.sin(bob_t * 1.1) * sway)
    frame.alpha_composite(sprite, (int(x - sprite.width / 2),
                                   int(y - sprite.height + bob)))
    return frame


def title_card(frame, t, t0=40.5, t1=44.5):
    """Series title fades in during the finale."""
    a = clamp((t - t0) / (t1 - t0) * 255)
    if a <= 0:
        return frame
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    f_big = ImageFont.truetype(FONT_BIG, 96)
    f_sm = ImageFont.truetype(FONT, 44)
    title = "ASTRAL AGE"
    # letter-spaced title (kept inside the frame: ~840 px wide at size 96)
    tw = sum(d.textlength(ch, font=f_big) + 16 for ch in title) - 16
    x = (W - tw) // 2
    y = 1450
    glow = glow_disc(700, (255, 214, 130), int(a * 0.35))
    layer.alpha_composite(glow, (int(W / 2 - 350), y - 260))
    for ch in title:
        d.text((x, y), ch, font=f_big, fill=(255, 226, 150, a))
        x += d.textlength(ch, font=f_big) + 16
    sub = "A  P I L O T  I N  S T A R L I G H T"
    sw = d.textlength(sub, font=f_sm)
    d.text(((W - sw) / 2, y + 130), sub, font=f_sm,
           fill=(200, 230, 255, a))
    frame.alpha_composite(layer)
    return frame


def shot_A(frame, t, ft):
    """Opening: ridge + ringed planet + traveller, slow push-in."""
    push = 1.0 + 0.05 * ft
    pl = PLANET.resize((int(860 * push), int(860 * push)), Image.LANCZOS)
    frame.alpha_composite(pl, (int(540 - pl.width / 2),
                               int(330 - pl.height / 2)))
    twinkle(frame, t)
    ground(frame, RIDGE_FAR, fill=(14, 9, 38), rim=(90, 60, 170))
    ground(frame, RIDGE)
    crystals_row(frame, t, [
        (180, 1620, 150, (120, 240, 255), 0.0),
        (905, 1600, 190, (255, 120, 220), 1.4),
        (990, 1640, 110, (255, 214, 130), 2.6),
    ])
    traveller(frame, TRAV_DOWN, 540, 1690, t)
    return frame


def shot_B(frame, t, ft):
    """Sigil ignition: traveller raises the staff, rune circle spins up."""
    frame.alpha_composite(PLANET, (620, 60))
    twinkle(frame, t)
    ground(frame, RIDGE_FAR, fill=(14, 9, 38), rim=(90, 60, 170))
    ground(frame, RIDGE)
    crystals_row(frame, t, [
        (180, 1620, 150, (120, 240, 255), 0.0),
        (905, 1600, 190, (255, 120, 220), 1.4),
    ])
    traveller(frame, TRAV_UP, 540, 1690, t)
    # sigil spins above the staff orb, fading in
    a = clamp(ft * 2.2 * 255)
    if a > 0:
        ang = t * 28
        sig = SIGIL.rotate(ang, resample=Image.BICUBIC, center=(360, 360))
        sig.putalpha(sig.split()[3].point(lambda v: v * a // 255))
        frame.alpha_composite(sig, (540 - 360, 300))
        glow = GLOW_GOLD.resize((680, 680), Image.LANCZOS)
        frame.alpha_composite(glow, (540 - 340, 300))
    return frame


def shot_C(frame, t, ft):
    """Portal: swirling star-gate opens, chrome shapes drift upward."""
    twinkle(frame, t)
    # portal slowly rotates and breathes
    ang = t * 12
    por = PORTAL.rotate(ang, resample=Image.BICUBIC, center=(450, 450))
    frame.alpha_composite(por, (540 - 450, 330))
    glow = GLOW_CYAN.resize((760, 760), Image.LANCZOS)
    frame.alpha_composite(glow, (540 - 380, 420))
    for i, ch in enumerate(CHROME):
        fx = 240 + i * 300 + int(math.sin(t * 0.7 + i * 2.1) * 40)
        fy = 1250 - int(((t * 60 + i * 260) % 900))
        frame.alpha_composite(ch, (fx, fy))
    ground(frame, RIDGE)
    traveller(frame, TRAV_UP, 540, 1690, t, sway=4)
    return frame


def shot_D(frame, t, ft):
    """Crystal forest walk: traveller crosses, crystals parallax past."""
    frame.alpha_composite(PLANET, (600, 30))
    twinkle(frame, t)
    ground(frame, RIDGE_FAR, fill=(14, 9, 38), rim=(90, 60, 170))
    # far crystals drift slowly, near crystals faster (parallax)
    drift = int(ft * 320)
    far = [(x - drift // 2, y, h, c, p) for (x, y, h, c, p) in
           [(150, 1500, 200, (120, 240, 255), 0.0),
            (520, 1520, 240, (255, 120, 220), 1.1),
            (880, 1490, 180, (255, 214, 130), 2.2)]]
    crystals_row(frame, t, [(x % 1200 - 60, y, h, c, p) for (x, y, h, c, p) in far])
    ground(frame, RIDGE)
    near = [(x - drift, 1660, h, c, p) for (x, h, c, p) in
            [(100, 260, (120, 240, 255), 0.5),
             (620, 320, (255, 120, 220), 1.6),
             (1020, 230, (255, 214, 130), 2.9)]]
    crystals_row(frame, t, [(x % 1300 - 110, y, h, c, p) for (x, y, h, c, p) in near])
    traveller(frame, TRAV_DOWN, 540, 1690, t, sway=8)
    return frame


def shot_E(frame, t, ft):
    """Close-up: the hooded traveller, glowing eyes, crystal light sweep."""
    # dark moody sky, planet fully in frame at top-right
    pl = PLANET.resize((480, 480), Image.LANCZOS)
    frame.alpha_composite(pl, (560, 40))
    twinkle(frame, t)
    # sweeping light across the face (soft, only in the first half)
    if ft < 0.6:
        sweep = int(lerp(-200, W + 200, (ft / 0.6)))
        beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd = ImageDraw.Draw(beam)
        bd.polygon([(sweep - 50, 0), (sweep + 50, 0),
                    (sweep + 110, H), (sweep - 10, H)],
                   fill=(255, 220, 160, 26))
        frame.alpha_composite(beam)
    # ridge grounds the shot; traveller stands on it, hem meeting the rock
    ground(frame, RIDGE)
    frame.alpha_composite(TRAV_BIG, (540 - TRAV_BIG.width // 2, 470))
    # crystal glow at the bottom corners
    frame.alpha_composite(GLOW_CYAN.resize((500, 500), Image.LANCZOS),
                          (-120, 1500))
    frame.alpha_composite(GLOW_GOLD.resize((500, 500), Image.LANCZOS),
                          (700, 1560))
    return frame


def shot_F(frame, t, ft):
    """Finale: ridge again, staff raised, beam of light, title card."""
    push = 1.04 + 0.02 * ft
    pl = PLANET.resize((int(860 * push), int(860 * push)), Image.LANCZOS)
    frame.alpha_composite(pl, (int(540 - pl.width / 2),
                               int(330 - pl.height / 2)))
    twinkle(frame, t)
    ground(frame, RIDGE_FAR, fill=(14, 9, 38), rim=(90, 60, 170))
    ground(frame, RIDGE)
    crystals_row(frame, t, [
        (180, 1620, 150, (120, 240, 255), 0.0),
        (905, 1600, 190, (255, 120, 220), 1.4),
        (990, 1640, 110, (255, 214, 130), 2.6),
    ])
    traveller(frame, TRAV_UP, 540, 1690, t)
    # beam of light from the staff orb into the sky
    beam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    bx = 540 + 120
    bd.polygon([(bx - 26, 700), (bx + 26, 700),
                (bx + 90, 0), (bx - 90, 0)],
               fill=(255, 240, 190, int(150 * min(1.0, ft * 2))))
    frame.alpha_composite(beam)
    glow = GLOW_GOLD.resize((620, 620), Image.LANCZOS)
    frame.alpha_composite(glow, (540 - 310, 330))
    title_card(frame, t)
    return frame


SHOTS = [
    (0.0, 7.5, shot_A),
    (7.5, 15.0, shot_B),
    (15.0, 22.5, shot_C),
    (22.5, 30.0, shot_D),
    (30.0, 37.5, shot_E),
    (37.5, 45.0, shot_F),
]
XFADE = 0.5  # seconds of crossfade at each cut


def compose_frame(i):
    t = i / FPS
    # find the shot
    for idx, (t0, t1, fn) in enumerate(SHOTS):
        if t < t1 or idx == len(SHOTS) - 1:
            break
    ft = (t - t0) / (t1 - t0)
    frame = base_frame().convert("RGBA")
    fn(frame, t, ft)
    # crossfade from the previous shot
    if idx > 0 and t - t0 < XFADE:
        pt0, pt1, pfn = SHOTS[idx - 1]
        pft = (t - pt0) / (pt1 - pt0)
        prev = base_frame().convert("RGBA")
        pfn(prev, t, pft)
        mix = (t - t0) / XFADE
        frame = Image.blend(prev.convert("RGB"), frame.convert("RGB"), mix)
        frame = frame.convert("RGBA")
    frame.alpha_composite(VIGNETTE)
    frame.alpha_composite(GRAINS[i % len(GRAINS)])
    return frame.convert("RGB")

# ---------------------------------------------------------------- audio
def synth_audio(path=AUDIO, sr=44100):
    """Original ambient synth score: detuned pad chords, pentatonic plucks,
    sparkle blips and a soft sub bass. Written as 16-bit stereo WAV."""
    n = int(sr * DUR)
    t = np.arange(n) / sr
    mix = np.zeros(n, dtype=np.float64)

    def env(a, r, n_, total):
        e = np.ones(n_)
        a_n = int(a * sr)
        r_n = int(r * sr)
        e[:a_n] = np.linspace(0, 1, a_n)
        e[-r_n:] = np.linspace(1, 0, r_n)
        return e

    # pad chords: Am9 -> Fmaj7 -> Cmaj7 -> Gadd9 (11.25 s each)
    chords = [
        [110.0, 130.81, 164.81, 196.0, 246.94],   # A2 C3 E3 G3 B3
        [87.31, 110.0, 130.81, 164.81],          # F2 A2 C3 E3
        [130.81, 164.81, 196.0, 246.94],         # C3 E3 G3 B3
        [98.0, 123.47, 146.83, 220.0],           # G2 B2 D3 A3
    ]
    seg = DUR / 4
    for ci, freqs in enumerate(chords):
        s0 = int(ci * seg * sr)
        s1 = int(min((ci + 1) * seg, DUR) * sr)
        m = s1 - s0
        e = env(2.0, 2.0, m, DUR)
        for f in freqs:
            for det in (-1.0015, 1.0015):
                tone = np.sin(2 * np.pi * f * det * t[s0:s1])
                tone += 0.4 * np.sin(2 * np.pi * f * 2 * det * t[s0:s1])
                tone += 0.18 * np.sin(2 * np.pi * f * 3 * det * t[s0:s1])
                mix[s0:s1] += tone * e * 0.055
        # sub bass on the root
        mix[s0:s1] += np.sin(2 * np.pi * freqs[0] / 2 * t[s0:s1]) * e * 0.10

    # pentatonic plucks (A C D E G across two octaves)
    scale = [220.0, 261.63, 293.66, 329.63, 392.0,
             440.0, 523.25, 587.33, 659.25, 783.99]
    step = 0.45
    k = 0
    while k * step < DUR - 1:
        tt = k * step
        f = scale[(k * 7 + 3) % len(scale)] if k % 5 else scale[(k // 5) % 5]
        s0 = int(tt * sr)
        L = int(1.4 * sr)
        s1 = min(n, s0 + L)
        tt_arr = np.arange(s1 - s0) / sr
        decay = np.exp(-tt_arr * 2.6)
        pluck = np.sin(2 * np.pi * f * tt_arr) * decay
        pluck += 0.3 * np.sin(2 * np.pi * f * 2 * tt_arr) * decay
        mix[s0:s1] += pluck * 0.16
        k += 1

    # sparkle blips, high and sparse
    for _ in range(26):
        tt = rng.uniform(2, DUR - 2)
        f = rng.uniform(1400, 3200)
        s0 = int(tt * sr)
        L = int(0.5 * sr)
        s1 = min(n, s0 + L)
        tt_arr = np.arange(s1 - s0) / sr
        blip = np.sin(2 * np.pi * f * tt_arr) * np.exp(-tt_arr * 9)
        mix[s0:s1] += blip * 0.05

    # master: gentle fade in/out, normalize
    fade = np.concatenate([np.linspace(0, 1, int(1.0 * sr)),
                           np.ones(n - int(1.0 * sr) - int(2.0 * sr)),
                           np.linspace(1, 0, int(2.0 * sr))])
    mix *= fade
    peak = np.max(np.abs(mix))
    mix = mix / peak * 0.72
    stereo = np.stack([mix, mix], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    import wave
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- render
def render():
    synth_audio()
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", AUDIO,
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", "-shortest", OUT,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(NFRAMES):
        frame = compose_frame(i)
        try:
            proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            break
        if i % 120 == 0:
            print(f"frame {i}/{NFRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed with code {proc.returncode}")
    if os.path.exists(AUDIO):
        os.remove(AUDIO)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    render()
