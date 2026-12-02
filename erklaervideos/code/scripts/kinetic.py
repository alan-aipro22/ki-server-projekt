#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kinetische Typo-Engine  --  Schritt 1
Hintergrund + Gitter + Text-Reveal (pro Buchstabe / pro Wort)
Nachbau des insiderforce.io-Looks.  1080x1920 @ 30fps
"""
import os, sys, math, random, json
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 30

# ---- Palette (aus dem Referenzvideo gemessen) ----
BG        = (235, 235, 235)
GRID_LINE = (225, 225, 225)
GRID_DOT  = (216, 216, 216)
INK       = (26, 26, 26)      # finales Schwarz
GHOST     = (200, 200, 200)   # Startfarbe beim Reveal
ACCENT    = (191, 113, 98)    # Terrakotta, nur sparsam

# ---- Gitter (gemessen: ~130 x 110 px bei 1080) ----
GRID_X, GRID_Y = 136, 116
DASH, GAP      = 9, 8
DOT_R          = 3.0

FONTDIR = os.environ.get("TTV_FONTDIR", "/home/claude/fonts/ttf")
FONTS = {
    "black":   f"{FONTDIR}/InterDisplay-Black.ttf",
    "bold":    f"{FONTDIR}/InterDisplay-Bold.ttf",
    "semi":    f"{FONTDIR}/InterDisplay-SemiBold.ttf",
    "medium":  f"{FONTDIR}/InterDisplay-Medium.ttf",
    "regular": f"{FONTDIR}/InterDisplay-Regular.ttf",
    "light":   f"{FONTDIR}/InterDisplay-Light.ttf",
    "italic":  f"{FONTDIR}/InterDisplay-MediumItalic.ttf",
    "bolditalic": f"{FONTDIR}/InterDisplay-BoldItalic.ttf",
}
_fcache = {}
def F(weight, size):
    k = (weight, int(size))
    if k not in _fcache:
        _fcache[k] = ImageFont.truetype(FONTS[weight], int(size))
    return _fcache[k]


# =========================================================
#  Hintergrund
# =========================================================
_bg_cache = None
def background():
    global _bg_cache
    if _bg_cache is not None:
        return _bg_cache.copy()
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    off_x, off_y = GRID_X // 2, GRID_Y // 2
    xs = list(range(off_x, W + 1, GRID_X))
    ys = list(range(off_y, H + 1, GRID_Y))
    step = DASH + GAP
    for x in xs:
        for y in range(0, H, step):
            d.line([(x, y), (x, min(y + DASH, H))], fill=GRID_LINE, width=2)
    for y in ys:
        for x in range(0, W, step):
            d.line([(x, y), (min(x + DASH, W), y)], fill=GRID_LINE, width=2)
    for x in xs:
        for y in ys:
            d.ellipse([x - DOT_R, y - DOT_R, x + DOT_R, y + DOT_R], fill=GRID_DOT)
    _bg_cache = img
    return img.copy()


# =========================================================
#  Easing
# =========================================================
def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3

def ease_out_back(t, s=1.30):
    t = max(0.0, min(1.0, t))
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


# =========================================================
#  Glyph-Cache: ein Buchstabe als RGBA-Bild
# =========================================================
_gcache = {}
def glyph(ch, weight, size):
    k = (ch, weight, int(size))
    if k in _gcache:
        return _gcache[k]
    f = F(weight, size)
    bbox = f.getbbox(ch)
    if bbox is None or ch == " ":
        im = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
        _gcache[k] = (im, 0, 0)
        return _gcache[k]
    pad = 6
    gw = bbox[2] - bbox[0] + pad * 2
    gh = bbox[3] - bbox[1] + pad * 2
    im = Image.new("RGBA", (max(gw, 1), max(gh, 1)), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((-bbox[0] + pad, -bbox[1] + pad), ch,
                            font=f, fill=(255, 255, 255, 255))
    _gcache[k] = (im, bbox[0] - pad, bbox[1] - pad)   # Offsets rel. Textursprung
    return _gcache[k]


# =========================================================
#  Run  =  ein Textstück mit eigener Größe/Gewicht
# =========================================================
class Run:
    def __init__(self, text, weight="medium", size=72, color=INK,
                 upper=False, track=0.0):
        self.text = text.upper() if upper else text
        self.weight = weight
        self.size = size
        self.color = color
        self.track = track            # Extra-Laufweite in px
    def width(self):
        f = F(self.weight, self.size)
        w = f.getlength(self.text)
        return w + self.track * max(len(self.text) - 1, 0)


class Line:
    """Eine Zeile aus mehreren Runs, horizontal zentriert."""
    def __init__(self, runs, y, gap=18, align="center", x=None, maxw=0.86):
        self.runs = runs
        # zu breite Zeilen automatisch verkleinern
        if maxw:
            limit = W * maxw
            tw = sum(r.width() for r in runs) + gap * (len(runs) - 1)
            if tw > limit:
                f = limit / tw
                for r in runs:
                    r.size = max(int(r.size * f), 10)
                gap = int(gap * f)
        self.y = y                    # Baseline-Mitte (Zeilenmitte)
        self.gap = gap                # Abstand zwischen Runs
        self.align = align
        self.x = x

    def total_width(self):
        return sum(r.width() for r in self.runs) + self.gap * (len(self.runs) - 1)

    def units(self, mode):
        """Zerlegt die Zeile in Animationseinheiten.
        mode 'letter' -> jeder Buchstabe, 'word' -> jedes Wort."""
        out = []
        tw = self.total_width()
        if self.align == "center":
            x = (W - tw) / 2
        elif self.align == "left":
            x = self.x if self.x is not None else 80
        else:
            x = (self.x if self.x is not None else W - 80) - tw
        for r in self.runs:
            f = F(r.weight, r.size)
            asc, desc = f.getmetrics()
            top = self.y - (asc - desc) / 2 - desc   # y-Ursprung für draw.text
            if mode == "word":
                cursor = x
                for w_i, word in enumerate(r.text.split(" ")):
                    ww = f.getlength(word) + r.track * max(len(word) - 1, 0)
                    out.append(dict(kind="word", text=word, run=r, x=cursor,
                                    top=top, w=ww,
                                    h=asc + desc))
                    cursor += ww + f.getlength(" ")
            else:
                cursor = x
                for ch in r.text:
                    cw = f.getlength(ch)
                    if ch != " ":
                        out.append(dict(kind="char", text=ch, run=r, x=cursor,
                                        top=top, w=cw, h=asc + desc))
                    cursor += cw + r.track
            x += r.width() + self.gap
        return out


# =========================================================
#  Element = animierte Zeile
# =========================================================
class TextElement:
    """
    mode      'letter' (Hero-Wörter) oder 'word' (kleine Zeilen)
    t0        Startzeit in s
    span      Zeitraum, über den die Einheiten starten
    dur       Dauer einer einzelnen Einheit
    order     'random' | 'ltr'
    """
    def __init__(self, line, t0, mode="letter", span=0.22, dur=0.20,
                 order="random", seed=0, scale0=0.32, ghost=GHOST):
        self.line = line
        self.t0 = t0
        self.mode = mode
        self.dur = dur
        self.scale0 = scale0
        self.ghost = ghost
        self.units = line.units(mode)
        n = max(len(self.units), 1)
        rnd = random.Random(seed)
        if order == "random":
            self.delays = [rnd.uniform(0, span) for _ in range(n)]
        else:
            step = span / max(n - 1, 1)
            self.delays = [i * step for i in range(n)]

    def end_time(self):
        return self.t0 + max(self.delays) + self.dur

    def draw(self, img, t):
        if t < self.t0:
            return
        for u, dly in zip(self.units, self.delays):
            p = (t - self.t0 - dly) / self.dur
            if p <= 0:
                continue
            p = ease_out_cubic(p)
            sc = self.scale0 + (1.0 - self.scale0) * p
            col = tuple(int(self.ghost[i] + (u["run"].color[i] - self.ghost[i]) * p)
                        for i in range(3))
            self._blit(img, u, sc, col)

    def _blit(self, img, u, sc, col):
        r = u["run"]
        if u["kind"] == "char":
            gim, ox, oy = glyph(u["text"], r.weight, r.size)
            if gim.size == (1, 1):
                return
            gw, gh = gim.size
            nw, nh = max(int(gw * sc), 1), max(int(gh * sc), 1)
            cx = u["x"] + ox + gw / 2
            cy = u["top"] + oy + gh / 2
            layer = gim.resize((nw, nh), Image.LANCZOS)
            tint = Image.new("RGBA", (nw, nh), col + (255,))
            tint.putalpha(layer.getchannel("A"))
            img.paste(tint, (int(cx - nw / 2), int(cy - nh / 2)), tint)
        else:
            f = F(r.weight, r.size)
            bbox = f.getbbox(u["text"])
            if bbox is None:
                return
            pad = 8
            gw = bbox[2] - bbox[0] + pad * 2
            gh = bbox[3] - bbox[1] + pad * 2
            tmp = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
            ImageDraw.Draw(tmp).text((-bbox[0] + pad, -bbox[1] + pad), u["text"],
                                     font=f, fill=col + (255,))
            nw, nh = max(int(gw * sc), 1), max(int(gh * sc), 1)
            cx = u["x"] + bbox[0] - pad + gw / 2
            cy = u["top"] + bbox[1] - pad + gh / 2
            layer = tmp.resize((nw, nh), Image.LANCZOS)
            img.paste(layer, (int(cx - nw / 2), int(cy - nh / 2)), layer)


# =========================================================
#  Szene = mehrere Elemente + Dauer
# =========================================================
class Scene:
    def __init__(self, dur):
        self.dur = dur
        self.elements = []
    def add(self, el):
        self.elements.append(el)
        return el
    def render(self, t):
        img = background()
        for el in self.elements:
            el.draw(img, t)
        return img


# =========================================================
#  Bausteine im Referenz-Layout
# =========================================================
# gemessene y-Positionen in % der Höhe
Y_KOPF   = 0.162
Y_HERO   = 0.212
Y_FAZIT  = 0.704
Y_FAZIT2 = 0.766
Y_NUM    = 0.425
Y_NAME   = 0.525

S_KLEIN  = 66     # kleine Zeile
S_HERO   = 150    # Hero-Wort
S_NUM    = 235    # #1
S_NAME   = 175    # /ghost


def sektion(nummer, name, t0=0.0):
    sc = Scene(dur=2.2)
    sc.add(TextElement(
        Line([Run(f"#{nummer}", "black", S_NUM)], int(H * Y_NUM)),
        t0=t0 + 0.10, mode="letter", span=0.16, dur=0.22, seed=1))
    sc.add(TextElement(
        Line([Run("/", "medium", S_NAME, color=(90, 90, 90)),
              Run(name, "black", S_NAME)], int(H * Y_NAME), gap=0),
        t0=t0 + 0.34, mode="letter", span=0.26, dur=0.20, seed=2))
    return sc


def block(kopf, hero, fazit_klein, fazit_hero):
    sc = Scene(dur=3.9)
    sc.add(TextElement(
        Line([Run(kopf, "medium", S_KLEIN)], int(H * Y_KOPF)),
        t0=0.05, mode="word", span=0.48, dur=0.22, order="ltr", seed=3))
    sc.add(TextElement(
        Line([Run(hero, "black", S_HERO, upper=True)], int(H * Y_HERO)),
        t0=0.60, mode="letter", span=0.22, dur=0.20, seed=4))
    sc.add(TextElement(
        Line([Run(fazit_klein, "medium", S_KLEIN)], int(H * Y_FAZIT)),
        t0=1.90, mode="word", span=0.42, dur=0.22, order="ltr", seed=5))
    sc.add(TextElement(
        Line([Run(fazit_hero, "black", S_HERO, upper=True)], int(H * Y_FAZIT2)),
        t0=2.45, mode="letter", span=0.24, dur=0.20, seed=6))
    return sc


# =========================================================
#  Render
# =========================================================
def render(scenes, outdir, a=None, b=None):
    os.makedirs(outdir, exist_ok=True)
    starts, acc = [], 0
    for s in scenes:
        starts.append(acc)
        acc += int(round(s.dur * FPS))
    a = 0 if a is None else a
    b = len(scenes) if b is None else b
    for i in range(a, b):
        s = scenes[i]
        n = int(round(s.dur * FPS))
        for k in range(n):
            img = s.render(k / FPS)
            img.save(f"{outdir}/f{starts[i]+k:05d}.png")
        print(f"Szene {i}: {n} Frames -> f{starts[i]:05d}..f{starts[i]+n-1:05d}", flush=True)
    return acc


if __name__ == "__main__":
    print("Modul. Siehe test_kin.py")
