#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Grafische Bausteine im insiderforce-Look."""
import math
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920

# =========================================================
#  Claude-Mark  (der Asterisk / Stern)
# =========================================================
# 11 Speichen, unterschiedlich lang, breit am Zentrum,
# schmal an der Spitze.  pointed=True -> spitze Enden (3D-Look)
SPOKE_LEN = [1.00, 0.86, 0.97, 0.80, 1.00, 0.88, 0.95, 0.83, 1.00, 0.87, 0.93]

_mark_cache = {}


def mark_alpha(size, pointed=False, rot=0.0, spokes=11):
    """RGBA-Alphamaske des Claude-Zeichens, size = Durchmesser in px."""
    key = (int(size), pointed, round(rot, 1), spokes)
    if key in _mark_cache:
        return _mark_cache[key]
    S = int(size)
    ss = 2                                   # Supersampling
    im = Image.new("L", (S * ss, S * ss), 0)
    d = ImageDraw.Draw(im)
    c = S * ss / 2.0
    R = c * 0.98
    w_in = R * (0.190 if not pointed else 0.165)
    w_out = R * (0.086 if not pointed else 0.0)
    r_in = R * 0.06
    for i in range(spokes):
        a = math.radians(rot + i * 360.0 / spokes)
        L = R * SPOKE_LEN[i % len(SPOKE_LEN)]
        ca, sa = math.cos(a), math.sin(a)
        nx, ny = -sa, ca
        p0 = (c + ca * r_in, c + sa * r_in)
        p1 = (c + ca * L, c + sa * L)
        poly = [(p0[0] + nx * w_in, p0[1] + ny * w_in),
                (p1[0] + nx * w_out, p1[1] + ny * w_out),
                (p1[0] - nx * w_out, p1[1] - ny * w_out),
                (p0[0] - nx * w_in, p0[1] - ny * w_in)]
        d.polygon(poly, fill=255)
        if not pointed:
            d.ellipse([p1[0] - w_out, p1[1] - w_out,
                       p1[0] + w_out, p1[1] + w_out], fill=255)
    d.ellipse([c - w_in * 1.70, c - w_in * 1.70,
               c + w_in * 1.70, c + w_in * 1.70], fill=255)
    im = im.resize((S, S), Image.LANCZOS)
    _mark_cache[key] = im
    return im


def mark_sprite(size, color=(26, 26, 26), pointed=False, rot=0.0,
                grad=True, shadow=True, blur=0.0):
    """Fertiges RGBA-Sprite inkl. weichem Schlagschatten."""
    a = mark_alpha(size, pointed, rot)
    S = a.size[0]
    pad = int(S * 0.34) if shadow else 4
    can = Image.new("RGBA", (S + pad * 2, S + pad * 2), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", can.size, (0, 0, 0, 0))
        m = Image.new("L", can.size, 0)
        m.paste(a, (pad + int(S * 0.055), pad + int(S * 0.095)))
        sh.putalpha(m.filter(ImageFilter.GaussianBlur(S * 0.085)))
        sh = Image.composite(Image.new("RGBA", can.size, (125, 125, 125, 130)),
                             Image.new("RGBA", can.size, (0, 0, 0, 0)),
                             sh.getchannel("A"))
        can.alpha_composite(sh)
    body = Image.new("RGBA", (S, S), color + (255,))
    if grad:
        g = Image.new("L", (1, S))
        for y in range(S):
            g.putpixel((0, y), int(96 - 78 * y / S))
        g = g.resize((S, S))
        light = Image.new("RGBA", (S, S), (255, 255, 255, 0))
        light.putalpha(g.point(lambda v: int(v * 0.34)))
        body.alpha_composite(light)
    body.putalpha(a)
    can.alpha_composite(body, (pad, pad))
    if blur > 0:
        can = can.filter(ImageFilter.GaussianBlur(blur))
    return can


def put_mark(img, sprite, cx, cy, scale=1.0, alpha=1.0):
    s = sprite
    if abs(scale - 1.0) > 0.01:
        nw = max(int(s.width * scale), 2)
        nh = max(int(s.height * scale), 2)
        s = s.resize((nw, nh), Image.LANCZOS)
    if alpha < 1.0:
        s = s.copy()
        s.putalpha(s.getchannel("A").point(lambda v: int(v * alpha)))
    img.paste(s, (int(cx - s.width / 2), int(cy - s.height / 2)), s)


# =========================================================
#  Gestrichelte Linien / Kreise
# =========================================================
def dashed_line(d, p0, p1, dash=11, gap=9, width=3, fill=(70, 70, 70)):
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 1:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    t = 0.0
    while t < L:
        e = min(t + dash, L)
        d.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * e, y0 + uy * e)],
               fill=fill, width=width)
        t = e + gap


def dashed_circle(d, cx, cy, r, dash_deg=13, gap_deg=11, width=3,
                  fill=(70, 70, 70)):
    a = 0.0
    while a < 360:
        b = min(a + dash_deg, 360)
        p0 = (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
        p1 = (cx + r * math.cos(math.radians(b)), cy + r * math.sin(math.radians(b)))
        d.line([p0, p1], fill=fill, width=width)
        a = b + gap_deg


# =========================================================
#  Schatten-Helfer
# =========================================================
def with_shadow(layer, off=(8, 16), blur=22, alpha=90):
    pad = blur * 3
    can = Image.new("RGBA", (layer.width + pad * 2, layer.height + pad * 2),
                    (0, 0, 0, 0))
    m = Image.new("L", can.size, 0)
    m.paste(layer.getchannel("A"), (pad + off[0], pad + off[1]))
    m = m.filter(ImageFilter.GaussianBlur(blur))
    sh = Image.new("RGBA", can.size, (60, 60, 60, 255))
    sh.putalpha(m.point(lambda v: int(v * alpha / 255)))
    can.alpha_composite(sh)
    can.alpha_composite(layer, (pad, pad))
    return can, pad


# =========================================================
#  Dunkle Prompt-/Settings-Karte
# =========================================================
def prompt_card(w, h, lines, footer_left="+", footer_right="Cura 5.7",
                font_body=None, font_small=None, radius=34,
                bg=(45, 45, 45)):
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=bg + (255,))
    pad = 34
    y = pad
    for ln in lines:
        if isinstance(ln, (tuple, list)):
            lab, val = ln
            d.text((pad, y), lab, font=font_body, fill=(206, 206, 206, 255))
            vw = d.textlength(val, font=font_body)
            d.text((w - pad - vw, y), val, font=font_body,
                   fill=(245, 245, 245, 255))
        else:
            d.text((pad, y), ln, font=font_body, fill=(232, 232, 232, 255))
        y += int(font_body.size * 1.42)
    # Fusszeile
    fy = h - pad - 34
    d.rounded_rectangle([pad, fy, pad + 46, fy + 40], radius=12,
                        outline=(105, 105, 105, 255), width=2)
    d.text((pad + 16, fy + 7), footer_left, font=font_small,
           fill=(170, 170, 170, 255))
    tw = d.textlength(footer_right, font=font_small)
    d.text((w - pad - 62 - tw, fy + 8), footer_right, font=font_small,
           fill=(150, 150, 150, 255))
    d.ellipse([w - pad - 44, fy, w - pad - 4, fy + 40], fill=(225, 225, 225, 255))
    d.polygon([(w - pad - 24, fy + 10), (w - pad - 33, fy + 22),
               (w - pad - 15, fy + 22)], fill=(40, 40, 40, 255))
    d.line([(w - pad - 24, fy + 18), (w - pad - 24, fy + 31)],
           fill=(40, 40, 40, 255), width=3)
    return card


# =========================================================
#  Pill / Label
# =========================================================
def pill(text, font, icon=None, pad_x=30, pad_y=17, bg=(35, 35, 35)):
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw = tmp.textlength(text, font=font)
    ih = font.size + 6
    iw = (ih + 16) if icon else 0
    w = int(tw + iw + pad_x * 2)
    h = int(font.size * 1.35 + pad_y * 2)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=int(h * 0.30),
                        fill=bg + (255,))
    x = pad_x
    if icon:
        draw_icon(d, icon, x, (h - ih) // 2, ih)
        x += ih + 16
    d.text((x, (h - font.size * 1.22) / 2), text, font=font,
           fill=(245, 245, 245, 255))
    return im


def draw_icon(d, kind, x, y, s):
    c = (245, 245, 245, 255)
    if kind == "sparkle":
        sparkle_path(d, x + s / 2, y + s / 2, s * 0.46, c)
        sparkle_path(d, x + s * 0.83, y + s * 0.22, s * 0.20, c)
    elif kind == "steps":
        for i in range(3):
            d.rectangle([x + i * s / 3.2, y + s - (i + 1) * s / 3.4,
                         x + (i + 1) * s / 3.2 - 4, y + s], fill=c)
    elif kind == "check":
        d.line([(x + s * .18, y + s * .55), (x + s * .42, y + s * .78),
                (x + s * .84, y + s * .24)], fill=c, width=max(int(s * .13), 3),
               joint="curve")
    elif kind == "mute":
        d.polygon([(x + s * .16, y + s * .38), (x + s * .34, y + s * .38),
                   (x + s * .54, y + s * .20), (x + s * .54, y + s * .80),
                   (x + s * .34, y + s * .62), (x + s * .16, y + s * .62)],
                  fill=c)
        d.line([(x + s * .64, y + s * .36), (x + s * .86, y + s * .64)],
               fill=c, width=max(int(s * .10), 3))
        d.line([(x + s * .86, y + s * .36), (x + s * .64, y + s * .64)],
               fill=c, width=max(int(s * .10), 3))
    elif kind == "arrows":
        d.line([(x + s * .12, y + s * .5), (x + s * .88, y + s * .5)],
               fill=c, width=max(int(s * .10), 3))
        for sx, dx in ((x + s * .12, 1), (x + s * .88, -1)):
            d.polygon([(sx, y + s * .5), (sx + dx * s * .20, y + s * .34),
                       (sx + dx * s * .20, y + s * .66)], fill=c)


def sparkle_path(d, cx, cy, r, fill=(26, 26, 26, 255)):
    k = r * 0.17
    d.polygon([(cx, cy - r), (cx + k, cy - k), (cx + r, cy),
               (cx + k, cy + k), (cx, cy + r), (cx - k, cy + k),
               (cx - r, cy), (cx - k, cy - k)], fill=fill)


# =========================================================
#  Handy-Mockup auf hellem Sockel
# =========================================================
def phone_mock(w, h, scroll=0.0, font=None, seed=7):
    import random
    rnd = random.Random(seed)
    inner_h = int(h * 2.3)
    panel = Image.new("RGBA", (w, inner_h), (34, 34, 34, 255))
    d = ImageDraw.Draw(panel)
    y = 26
    pad = 22
    accents = [(214, 92, 74), (108, 160, 120), (110, 130, 190), (200, 170, 90)]
    while y < inner_h - 40:
        kind = rnd.random()
        if kind < 0.14:
            d.rounded_rectangle([pad, y, pad + rnd.randint(90, 150), y + 26],
                                radius=7, fill=rnd.choice(accents) + (255,))
            y += 40
        elif kind < 0.34:
            bw = rnd.randint(int(w * .45), int(w * .82))
            d.rounded_rectangle([pad, y, pad + bw, y + 20], radius=6,
                                fill=(198, 198, 198, 255))
            y += 32
        elif kind < 0.55:
            d.rounded_rectangle([pad, y, w - pad, y + int(h * .17)],
                                radius=14, fill=(48, 48, 48, 255))
            yy = y + 16
            for _ in range(3):
                d.rounded_rectangle([pad + 16, yy, pad + 16 + rnd.randint(int(w*.3), int(w*.62)), yy + 12],
                                    radius=5, fill=(120, 120, 120, 255))
                yy += 22
            y += int(h * .17) + 18
        else:
            for _ in range(rnd.randint(2, 4)):
                d.rounded_rectangle([pad, y, pad + rnd.randint(int(w*.4), int(w*.86)), y + 12],
                                    radius=5, fill=(126, 126, 126, 255))
                y += 22
            y += 12
    off = int(scroll * (inner_h - h))
    view = panel.crop((0, off, w, off + h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=30, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(view, (0, 0), mask)
    return out


def phone_stage(w, h, scroll=0.0, seed=7):
    """Handy-Mockup auf hellem Sockel, wie in der Referenz."""
    pedestal_w = int(w * 1.55)
    can = Image.new("RGBA", (pedestal_w, int(h * 1.30)), (0, 0, 0, 0))
    d = ImageDraw.Draw(can)
    px = (pedestal_w - int(w * 1.18)) // 2
    d.rounded_rectangle([px, int(h * 0.10), px + int(w * 1.18), int(h * 1.28)],
                        radius=int(w * 0.55), fill=(226, 226, 226, 255))
    ph = phone_mock(w, h, scroll, seed=seed)
    sh, pad = with_shadow(ph, off=(0, 26), blur=34, alpha=115)
    can.alpha_composite(sh, ((pedestal_w - sh.width) // 2, -pad + 6))
    return can


class Phone:
    """Handy-Mockup mit scrollendem Inhalt auf hellem Sockel."""
    def __init__(self, w, h, seed=7):
        self.w, self.h = w, h
        self.panel = _tall_panel(w, int(h * 2.4), seed)
        self.mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(self.mask).rounded_rectangle([0, 0, w - 1, h - 1],
                                                    radius=30, fill=255)
        pw = int(w * 1.62)
        ped = Image.new("RGBA", (pw, int(h * 1.34)), (0, 0, 0, 0))
        d = ImageDraw.Draw(ped)
        px = (pw - int(w * 1.20)) // 2
        d.rounded_rectangle([px, int(h * 0.12), px + int(w * 1.20), int(h * 1.32)],
                            radius=int(w * 0.58), fill=(226, 226, 226, 255))
        self.ped = ped

    def frame(self, scroll):
        view = self.panel.crop((0, int(scroll * (self.panel.height - self.h)),
                                self.w, int(scroll * (self.panel.height - self.h)) + self.h))
        ph = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        ph.paste(view, (0, 0), self.mask)
        sh, pad = with_shadow(ph, off=(0, 26), blur=34, alpha=115)
        can = self.ped.copy()
        can.alpha_composite(sh, ((can.width - sh.width) // 2, -pad + 8))
        return can


def _tall_panel(w, inner_h, seed):
    import random
    rnd = random.Random(seed)
    panel = Image.new("RGBA", (w, inner_h), (34, 34, 34, 255))
    d = ImageDraw.Draw(panel)
    y, pad = 26, 22
    accents = [(214, 92, 74), (108, 160, 120), (110, 130, 190), (200, 170, 90)]
    while y < inner_h - 40:
        k = rnd.random()
        if k < 0.14:
            d.rounded_rectangle([pad, y, pad + rnd.randint(90, 160), y + 26],
                                radius=7, fill=rnd.choice(accents) + (255,))
            y += 42
        elif k < 0.36:
            d.rounded_rectangle([pad, y, pad + rnd.randint(int(w * .45), int(w * .82)),
                                 y + 20], radius=6, fill=(200, 200, 200, 255))
            y += 34
        elif k < 0.58:
            bh = int(w * .42)
            d.rounded_rectangle([pad, y, w - pad, y + bh], radius=14,
                                fill=(48, 48, 48, 255))
            yy = y + 16
            for _ in range(3):
                d.rounded_rectangle([pad + 16, yy,
                                     pad + 16 + rnd.randint(int(w * .3), int(w * .6)),
                                     yy + 12], radius=5, fill=(124, 124, 124, 255))
                yy += 24
            y += bh + 18
        else:
            for _ in range(rnd.randint(2, 4)):
                d.rounded_rectangle([pad, y,
                                     pad + rnd.randint(int(w * .4), int(w * .86)),
                                     y + 12], radius=5, fill=(128, 128, 128, 255))
                y += 24
            y += 12
    return panel
