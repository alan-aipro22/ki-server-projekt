#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dunkler Erklaer-Look nach dem Muster der LernWerkFabrik-Reels:
eine durchgehende technische Grafik, die sich veraendert, Ueberschrift
oben links Wort fuer Wort, Messwert-Panels, Formel live gerechnet,
MERKE-Karte am Ende. Rot/Orange = Problem, Gruen = Loesung.

Erstes Video: 'Speed 300 - gedruckt 143' (Volumengeschwindigkeit).

  python dunkel.py test      Kontaktbogen der Schluesselmomente
  python dunkel.py render    Frames + MP4
"""
import os, sys, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
import kinetic as K
import parts as P
import bambu as B
import video as V

W, H, FPS = 1080, 1920, 30
DUR = 28.0
SS = 2

HIER = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(HIER, "..", "fonts", "barlow")
OUT_DIR = os.path.join(HIER, "..", "videos", "insta_speed_volumen")
FRAMES = os.path.join(HIER, "..", ".work", "dunkel_frames")

# ---- Palette ----
BG = (13, 14, 16)
GRID = (21, 23, 27)
GRID2 = (27, 29, 34)
WEISS = (242, 241, 236)
GRAU = (138, 143, 151)
DUNKELGRAU = (82, 86, 93)
ORANGE = (255, 124, 40)
ROT = (240, 66, 54)
GRUEN = (70, 214, 122)
PLA = (242, 180, 62)
PLA_D = (204, 140, 38)
PANEL = (21, 23, 26)
PANEL_RAND = (44, 47, 53)
METALL = (64, 68, 75)
METALL_H = (84, 88, 96)
METALL_K = (36, 38, 43)
MESSING = (196, 158, 86)
MESSING_H = (222, 188, 118)
BOHRUNG = (15, 16, 18)
FARBEN = {"w": WEISS, "o": ORANGE, "r": ROT, "g": GRUEN, "d": GRAU}
EINHEITEN = {"mm/s", "mm/s.", "mm³/s", "mm³/s.", "mm"}


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def e_io(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def e_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def e_back(x, s=1.4):
    x = clamp(x) - 1
    return x * x * ((s + 1) * x + s) + 1


def mix(a, b, x):
    return a + (b - a) * x


def mixc(a, b, x):
    return tuple(int(a[i] + (b[i] - a[i]) * x) for i in range(3))


# ---------------------------------------------------------------
#  Schriften
# ---------------------------------------------------------------
_fc = {}


def BC(gew, gr):
    k = ("bc", gew, int(gr))
    if k not in _fc:
        _fc[k] = ImageFont.truetype(f"{FB}/BarlowCondensed-{gew}.ttf", int(gr))
    return _fc[k]


def IN(gew, gr):
    return K.F(gew, gr)


_wc = {}


def wort(text, font, farbe, sperr=0.0):
    """Ein Wort als RGBA-Sprite, gecacht."""
    k = (text, id(font), farbe, sperr)
    if k in _wc:
        return _wc[k]
    if sperr:
        breite = sum(font.getlength(c) for c in text) + sperr * (len(text) - 1)
    else:
        breite = font.getlength(text)
    asc, desc = font.getmetrics()
    im = Image.new("RGBA", (int(breite) + 8, asc + desc + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if sperr:
        x = 4
        for c in text:
            d.text((x, 4), c, font=font, fill=farbe + (255,))
            x += font.getlength(c) + sperr
    else:
        d.text((4, 4), text, font=font, fill=farbe + (255,))
    _wc[k] = (im, asc)
    return _wc[k]


def setze(img, sp, x, y, alpha=1.0):
    """Sprite mit linker oberer Ecke auf (x, y)."""
    if alpha <= 0.003:
        return
    if alpha < 0.997:
        sp = sp.copy()
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * alpha)))
    img.paste(sp, (int(x), int(y)), sp)


def setze_m(img, sp, cx, cy, alpha=1.0):
    setze(img, sp, cx - sp.width / 2, cy - sp.height / 2, alpha)


_rc = {}


def rr(w, h, r, fill, rand=None, rbreite=2):
    """Glatte abgerundete Flaeche (2x gezeichnet, verkleinert)."""
    k = (int(w), int(h), r, fill, rand, rbreite)
    if k in _rc:
        return _rc[k]
    im = Image.new("RGBA", (int(w) * 2, int(h) * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=r * 2,
                        fill=None if fill is None else fill + (255,),
                        outline=None if rand is None else rand + (255,),
                        width=rbreite * 2)
    im = im.resize((int(w), int(h)), Image.LANCZOS)
    _rc[k] = im
    return im


def haken(d, x, y, gr, farbe, breite=5):
    d.line([(x, y + gr * 0.55), (x + gr * 0.38, y + gr * 0.9),
            (x + gr, y + gr * 0.1)], fill=farbe, width=breite, joint="curve")


def kreuz(d, x, y, gr, farbe, breite=5):
    d.line([(x, y), (x + gr, y + gr)], fill=farbe, width=breite)
    d.line([(x + gr, y), (x, y + gr)], fill=farbe, width=breite)


def pfeil(d, a, b, farbe, breite=4, spitze=16):
    d.line([a, b], fill=farbe, width=breite)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for s in (-0.5, 0.5):
        d.line([b, (b[0] - spitze * math.cos(ang + s), b[1] - spitze * math.sin(ang + s))],
               fill=farbe, width=breite)


# ---------------------------------------------------------------
#  Hintergrund
# ---------------------------------------------------------------
def _hg():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for i, x in enumerate(range(0, W, 54)):
        d.line([(x, 0), (x, H)], fill=GRID2 if i % 4 == 0 else GRID, width=1)
    for i, y in enumerate(range(0, H, 54)):
        d.line([(0, y), (W, y)], fill=GRID2 if i % 4 == 0 else GRID, width=1)
    a = np.asarray(img, np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.45) / H) ** 2)
    a *= np.clip(1.15 - v * 1.1, 0.35, 1.0)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


HG = _hg()


def _blende():
    """Dunkle Verlaeufe oben und unten, damit Text ueber der Grafik lesbar
       bleibt - so wie bei LWF die Grafik oben ins Schwarz laeuft."""
    a = np.zeros((H, W), np.float32)
    y = np.arange(H, dtype=np.float32)
    oben = np.clip(1 - (y - 330) / 260, 0, 1) ** 1.4
    unten = np.clip((y - 1560) / 260, 0, 1) ** 1.2
    a[:] = np.maximum(oben, unten)[:, None] * 245
    m = Image.fromarray(a.astype(np.uint8), "L")
    farbe = Image.new("RGBA", (W, H), BG + (255,))
    farbe.putalpha(m)
    return farbe


BLENDE = _blende()


# ---------------------------------------------------------------
#  Weltgrafik: Hotend im Schnitt
# ---------------------------------------------------------------
WW, WH = 900, 1100
CXW = 450
BORE_L, BORE_R = 431, 469
Y_HB0, Y_HB1 = 300, 390          # Heatbreak
Y_BL0, Y_BL1 = 390, 620          # Heizblock
Y_DUESE_SP = 760                 # Duesenspitze
Y_BETT = 790
PATRONE = (318, 505, 46)


def _schraffur(groesse, maske, farbe, abstand=14, breite=3):
    lay = Image.new("RGBA", groesse, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    w, h = groesse
    for x in range(-h, w, abstand * SS):
        d.line([(x, h), (x + h, 0)], fill=farbe + (255,), width=breite)
    out = Image.new("RGBA", groesse, (0, 0, 0, 0))
    out.paste(lay, (0, 0), maske)
    return out


def _statisch():
    """Alle unbeweglichen Teile, einmal vorberechnet."""
    S = SS
    gr = (WW * S, WH * S)
    img = Image.new("RGBA", gr, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def R(x0, y0, x1, y1):
        return [x0 * S, y0 * S, x1 * S, y1 * S]

    # Kuehlkoerper: Rippen + Mittelteil
    for i in range(7):
        y = 50 + i * 36
        d.rounded_rectangle(R(282, y, 618, y + 22), radius=6 * S,
                            fill=METALL_H + (255,))
    d.rectangle(R(395, 40, 505, Y_HB0), fill=METALL + (255,))
    # Heatbreak
    d.rectangle(R(416, Y_HB0, 484, Y_HB1), fill=METALL_K + (255,))
    # Heizblock
    d.rounded_rectangle(R(245, Y_BL0, 655, Y_BL1), radius=10 * S,
                        fill=METALL + (255,))
    # Duese: Sechskant + Kegel (Messing)
    d.rectangle(R(362, 600, 538, 676), fill=MESSING + (255,))
    d.polygon([(362 * S, 676 * S), (538 * S, 676 * S), (478 * S, Y_DUESE_SP * S),
               (422 * S, Y_DUESE_SP * S)], fill=MESSING + (255,))

    # Schraffur ueber die Schnittflaechen
    maske = img.getchannel("A")
    schr_m = _schraffur(gr, maske, METALL_H, 16, 3)
    img.alpha_composite(schr_m)
    # Messing eigene, hellere Schraffur
    mm = Image.new("L", gr, 0)
    ImageDraw.Draw(mm).polygon([(362 * S, 600 * S), (538 * S, 600 * S), (538 * S, 676 * S),
                                (478 * S, Y_DUESE_SP * S), (422 * S, Y_DUESE_SP * S),
                                (362 * S, 676 * S)], fill=255)
    img.alpha_composite(_schraffur(gr, mm, MESSING_H, 14, 3))

    d = ImageDraw.Draw(img)
    # Bohrung freilegen (durchgehender Kanal)
    d.rectangle(R(BORE_L, 0, BORE_R, 720), fill=BOHRUNG + (255,))
    d.polygon([(BORE_L * S, 720 * S), (BORE_R * S, 720 * S),
               ((CXW + 4) * S, (Y_DUESE_SP - 2) * S), ((CXW - 4) * S, (Y_DUESE_SP - 2) * S)],
              fill=BOHRUNG + (255,))
    # Kanten
    for box in (R(245, Y_BL0, 655, Y_BL1),):
        d.rounded_rectangle(box, radius=10 * S, outline=(110, 115, 124, 255), width=2 * S)
    # Heizpatrone (Gehaeuse) + Thermistor
    x, y, r = PATRONE
    d.ellipse(R(x - r, y - r, x + r, y + r), fill=(28, 20, 18, 255),
              outline=(120, 70, 50, 255), width=3 * S)
    d.ellipse(R(578, 452, 612, 486), fill=(30, 32, 36, 255),
              outline=(110, 115, 124, 255), width=2 * S)

    # Druckbett
    d.rectangle(R(-20, Y_BETT, WW + 20, Y_BETT + 38), fill=(30, 32, 36, 255))
    d.line([(0, Y_BETT * S), (WW * S, Y_BETT * S)], fill=(92, 96, 104, 255), width=3 * S)
    for x in range(0, WW, 22):
        d.line([(x * S, (Y_BETT + 8) * S), ((x + 10) * S, (Y_BETT + 30) * S)],
               fill=(40, 42, 47, 255), width=S)
    return img


STATISCH = _statisch()


def _int(t, f, schritt=1 / 120):
    """Numerisches Integral einer Geschwindigkeitsfunktion (vorberechnet)."""
    n = int(DUR / schritt) + 2
    werte = np.zeros(n, np.float32)
    acc = 0.0
    for i in range(n):
        werte[i] = acc
        acc += f(i * schritt) * schritt
    return werte, schritt


def ueberlast(t):
    """0 = normal (143 mm/s), 1 = erzwungen 300 mm/s - Duese kommt nicht nach."""
    rauf = e_io((t - 9.0) / 0.7)
    runter = e_io((t - 10.7) / 0.5)
    return clamp(rauf - runter)


def _vorschub(t):
    return 1.0 + 1.1 * ueberlast(t)


VORSCHUB, _VS = _int(0, _vorschub)


def weg(t):
    i = int(clamp(t, 0, DUR) / _VS)
    return float(VORSCHUB[min(i, len(VORSCHUB) - 1)])


def welt(t):
    """Weltbild (RGBA, SS-fach) und Glut-Maske (L, Viertel)."""
    S = SS
    ov = ueberlast(t)
    img = STATISCH.copy()
    d = ImageDraw.Draw(img)
    s_pos = weg(t)

    def R(x0, y0, x1, y1):
        return [x0 * S, y0 * S, x1 * S, y1 * S]

    kern_y = mix(468, 700, e_io(ov))        # bis hier ist das Filament fest
    hitze = mix(1.0, 0.55, ov)

    # Schmelze: Kanal unterhalb des Kerns
    for y in range(int(kern_y) - 40, 720, 3):
        q = clamp((y - (kern_y - 40)) / 220)
        c = mixc(PLA, (255, 104, 36), q)
        c = mixc((150, 90, 30), c, hitze)
        d.rectangle(R(BORE_L + 1, y, BORE_R - 1, y + 3), fill=c + (255,))
    d.polygon([((BORE_L + 1) * S, 720 * S), ((BORE_R - 1) * S, 720 * S),
               ((CXW + 3) * S, (Y_DUESE_SP - 3) * S), ((CXW - 3) * S, (Y_DUESE_SP - 3) * S)],
              fill=mixc((150, 90, 30), (255, 96, 32), hitze) + (255,))
    # Ueberlast: Kanalwaende pulsieren rot
    if ov > 0.05:
        puls = 0.6 + 0.4 * math.sin(t * 14.0)
        c = mixc(METALL, ROT, ov * puls) + (255,)
        for x in (BORE_L - 4, BORE_R + 4):
            d.line([(x * S, (kern_y - 60) * S), (x * S, 718 * S)], fill=c, width=4 * S)
    # Fliesspfeile in der Schmelze
    for k in range(4):
        y = (kern_y + 10) + ((s_pos * 70 + k * 60) % 240)
        if y < 712:
            d.line([((CXW - 9) * S, (y - 8) * S), (CXW * S, y * S),
                    ((CXW + 9) * S, (y - 8) * S)], fill=(255, 220, 170, 200), width=2 * S)

    # fester Filamentkern mit Spitze
    d.rectangle(R(BORE_L + 1, -60, BORE_R - 1, kern_y - 26), fill=PLA + (255,))
    d.polygon([((BORE_L + 1) * S, (kern_y - 26) * S), ((BORE_R - 1) * S, (kern_y - 26) * S),
               (CXW * S, kern_y * S)], fill=PLA + (255,))
    # Riefen auf dem Filament (zeigen den Vorschub)
    off = (s_pos * 90) % 30
    y = -60 + off
    while y < kern_y - 30:
        d.line([((BORE_L + 3) * S, y * S), ((BORE_R - 3) * S, (y + 9) * S)],
               fill=PLA_D + (255,), width=2 * S)
        y += 30
    # Filament oberhalb des Kuehlkoerpers sichtbar
    d.rectangle(R(BORE_L, -60, BORE_R, 40), fill=PLA + (255,))
    y = -60 + off
    while y < 40:
        d.line([((BORE_L + 2) * S, y * S), ((BORE_R - 2) * S, (y + 9) * S)],
               fill=PLA_D + (255,), width=2 * S)
        y += 30

    # Raupe auf dem Bett: Duese faehrt nach rechts, Linie bleibt links liegen
    dicke = mix(30, 15, ov)
    bett = s_pos * 80
    x = CXW
    while x > -40:
        lueck = False
        if ov > 0.15:
            phase = (x + bett) % 120
            lueck = phase < 46 * ov
        if not lueck:
            q = clamp((CXW - x) / 320)
            c = mixc((255, 138, 52), (190, 130, 44), q)
            d.rectangle(R(x - 6, Y_BETT - dicke, x, Y_BETT), fill=c + (255,))
        x -= 6
    d.ellipse(R(CXW - 14, Y_BETT - dicke, CXW + 6, Y_BETT), fill=(255, 150, 60, 255))
    # Querriefen auf der Raupe
    off = bett % 34
    x = CXW - off
    while x > 0:
        d.line([(x * S, (Y_BETT - dicke + 3) * S), (x * S, (Y_BETT - 3) * S)],
               fill=(150, 100, 34, 255), width=S)
        x -= 34

    # Heizpatrone gluehend
    px, py, pr = PATRONE
    glut = 0.8 + 0.2 * math.sin(t * 6.0)
    d.ellipse(R(px - pr * 0.55, py - pr * 0.55, px + pr * 0.55, py + pr * 0.55),
              fill=mixc((80, 20, 10), (255, 90, 30), glut) + (255,))

    # Glut-Maske in Viertelaufloesung
    g = Image.new("L", (WW // 4, WH // 4), 0)
    gd = ImageDraw.Draw(g)
    q = 1 / 4
    gd.rectangle([BORE_L * q, (kern_y - 30) * q, BORE_R * q, 720 * q], fill=int(200 * hitze))
    gd.ellipse([(px - pr) * q, (py - pr) * q, (px + pr) * q, (py + pr) * q], fill=int(230 * glut))
    gd.rectangle([(CXW - 120) * q, (Y_BETT - dicke) * q, CXW * q, Y_BETT * q], fill=150)
    return img, g


# ---------------------------------------------------------------
#  Kamera
# ---------------------------------------------------------------
# (Zeit, Massstab, Welt-x, Welt-y, Bild-x, Bild-y)
KAM = [
    (0.0, 1.00, 450, 560, 540, 840),
    (2.8, 1.03, 450, 560, 540, 840),
    (3.7, 1.55, 450, 560, 540, 860),
    (6.3, 1.60, 450, 560, 540, 860),
    (7.0, 1.15, 450, 600, 520, 830),
    (10.8, 1.18, 440, 600, 520, 830),
    (11.7, 1.60, 260, 760, 560, 900),
    (13.8, 1.66, 260, 760, 560, 900),
    (14.6, 0.55, 450, 470, 540, 700),
    (20.8, 0.56, 450, 470, 540, 700),
    (21.5, 0.66, 450, 470, 540, 690),
    (28.0, 0.68, 450, 470, 540, 690),
]


def kamera(t):
    for i in range(len(KAM) - 1):
        a, b = KAM[i], KAM[i + 1]
        if a[0] <= t <= b[0]:
            x = e_io((t - a[0]) / max(b[0] - a[0], 1e-6))
            return tuple(mix(a[k], b[k], x) for k in range(1, 6))
    return KAM[-1][1:]


def w2s(t, wx, wy):
    s, cx, cy, sx, sy = kamera(t)
    return sx + (wx - cx) * s, sy + (wy - cy) * s


def grafik(img, t, alpha=1.0):
    if alpha <= 0:
        return
    s, cx, cy, sx, sy = kamera(t)
    wimg, glut = welt(t)
    gw, gh = int(WW * s), int(WH * s)
    klein = wimg.resize((gw, gh), Image.BOX if s < 1 else Image.BILINEAR)
    x0, y0 = sx - cx * s, sy - cy * s
    # Glut: weichgezeichnet, orange, additiv
    gl = glut.filter(ImageFilter.GaussianBlur(7)).resize((gw, gh), Image.BILINEAR)
    voll = Image.new("L", (W, H), 0)
    voll.paste(gl, (int(x0), int(y0)))
    if alpha < 1:
        voll = voll.point(lambda v: int(v * alpha))
    glow = Image.merge("RGB", [voll.point(lambda v: int(v * 1.0)),
                               voll.point(lambda v: int(v * 0.42)),
                               voll.point(lambda v: int(v * 0.12))])
    img.paste(ImageChops.add(img, glow))
    setze(img, klein, x0, y0, alpha)


# ---------------------------------------------------------------
#  Ueberschrift oben links
# ---------------------------------------------------------------
HX, HY, HZ = 92, 228, 102


class Ueberschrift:
    def __init__(self, t0, t1, zeilen, akzent=ORANGE, gr=100):
        self.t0, self.t1 = t0, t1
        self.akzent = akzent
        self.zeilen = zeilen
        f = BC("ExtraBold", gr)
        breit = max(sum(f.getlength(self._t(w)) for w, _, _ in z) +
                    f.getlength(" ") * (len(z) - 1) for z in zeilen)
        self.gr = int(gr * min(1.0, 840 / breit))

    @staticmethod
    def _t(w):
        return w if w in EINHEITEN else w.upper()

    def draw(self, img, t):
        if not (self.t0 - 0.01 <= t <= self.t1):
            return
        raus = e_io((t - (self.t1 - 0.16)) / 0.16)
        f = BC("ExtraBold", self.gr)
        zh = self.gr * 1.02
        sichtbar = 0
        for zi, zeile in enumerate(self.zeilen):
            x = HX
            y = HY + zi * zh - 26 * raus
            for text, fk, tw in zeile:
                p = 1.0 if tw < 0 else e_out((t - tw) / 0.17)
                txt = self._t(text)
                sp, _ = wort(txt, f, FARBEN[fk])
                if p > 0:
                    sichtbar = max(sichtbar, zi + 1)
                    setze(img, sp, x - 4, y + 22 * (1 - p) - 4, p * (1 - raus))
                x += f.getlength(txt) + f.getlength(" ")
        if sichtbar:
            d = ImageDraw.Draw(img)
            h = sichtbar * zh - 14
            c = mixc(BG, self.akzent, 1 - raus)
            d.rectangle([60, HY + 6, 69, HY + 6 + h], fill=c)


# ---------------------------------------------------------------
#  Messwert-Panel
# ---------------------------------------------------------------
class Messwert:
    def __init__(self, x, y, w, label, einheit, farbe, keys, t_ein, t_aus,
                 balken=None, plakette=None, haken_t=None, h=172, dez=0):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.label, self.einheit, self.farbe = label, einheit, farbe
        self.keys = keys                       # [(t, wert), ...]
        self.t_ein, self.t_aus = t_ein, t_aus
        self.balken = balken                   # (max, marke) oder None
        self.plakette = plakette               # (t, text, farbe)
        self.haken_t = haken_t
        self.dez = dez

    def wert(self, t):
        k = self.keys
        if t <= k[0][0]:
            return k[0][1]
        for a, b in zip(k, k[1:]):
            if a[0] <= t <= b[0]:
                return mix(a[1], b[1], e_out((t - a[0]) / (b[0] - a[0])))
        return k[-1][1]

    def draw(self, img, t):
        if not (self.t_ein <= t <= self.t_aus):
            return
        p = e_out((t - self.t_ein) / 0.22) * (1 - e_io((t - (self.t_aus - 0.18)) / 0.18))
        if p <= 0:
            return
        lay = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        lay.paste(rr(self.w, self.h, 16, PANEL, PANEL_RAND, 2), (0, 0))
        d = ImageDraw.Draw(lay)
        sp, _ = wort(self.label, IN("semi", 22), GRAU, sperr=2.2)
        setze(lay, sp, 22, 16)
        v = self.wert(t)
        txt = f"{v:.{self.dez}f}".replace(".", ",")
        fv = BC("ExtraBold", 92)
        sp, _ = wort(txt, fv, self.farbe)
        setze(lay, sp, 18, 38)
        fu = BC("SemiBold", 40)
        sp2, _ = wort(self.einheit, fu, GRAU)
        setze(lay, sp2, 18 + fv.getlength(txt) + 10, 80)
        if self.balken:
            mx, marke = self.balken
            bx, by, bw = 24, self.h - 26, self.w - 48
            d.rounded_rectangle([bx, by, bx + bw, by + 7], radius=3, fill=(40, 43, 49, 255))
            fw = bw * clamp(v / mx)
            if fw > 2:
                d.rounded_rectangle([bx, by, bx + fw, by + 7], radius=3,
                                    fill=self.farbe + (255,))
            if marke is not None:
                mxp = bx + bw * marke / mx
                d.line([(mxp, by - 8), (mxp, by + 15)], fill=WEISS + (255,), width=3)
        if self.plakette and t >= self.plakette[0]:
            q = e_back((t - self.plakette[0]) / 0.28)
            txt_p, fp = self.plakette[1], self.plakette[2]
            f = BC("Bold", 34)
            pw = int(f.getlength(txt_p) + 26)
            pl = rr(pw, 46, 10, fp)
            pd = ImageDraw.Draw(pl)
            pd.text((13, 3), txt_p, font=f, fill=(255, 255, 255, 255))
            pl = pl.resize((max(int(pw * q), 2), max(int(46 * q), 2)), Image.LANCZOS)
            setze(lay, pl, self.w - 22 - pw / 2 - pl.width / 2, 22 + 23 - pl.height / 2)
        if self.haken_t is not None and t >= self.haken_t:
            q = e_back((t - self.haken_t) / 0.3)
            r = 22 * q
            cx, cy = self.w - 46, 46
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GRUEN + (255,))
            if q > 0.6:
                haken(d, cx - 11, cy - 10, 22, (15, 30, 20, 255), 5)
        s = 0.94 + 0.06 * p
        if s < 0.999:
            lay = lay.resize((int(self.w * s), int(self.h * s)), Image.LANCZOS)
        setze(img, lay, self.x + self.w * (1 - s) / 2, self.y + self.h * (1 - s) / 2, p)


# ---------------------------------------------------------------
#  Hinweis-Pillen an der Grafik
# ---------------------------------------------------------------
class Hinweis:
    def __init__(self, text, wx, wy, dx, dy, t_ein, t_aus, farbe=GRAU, welt_y=None):
        self.text, self.wx, self.wy = text, wx, wy
        self.dx, self.dy = dx, dy
        self.t_ein, self.t_aus = t_ein, t_aus
        self.farbe = farbe
        self.welt_y = welt_y

    def draw(self, img, t):
        if not (self.t_ein <= t <= self.t_aus):
            return
        p = e_out((t - self.t_ein) / 0.25) * (1 - e_io((t - (self.t_aus - 0.15)) / 0.15))
        wy = self.welt_y(t) if self.welt_y else self.wy
        px, py = w2s(t, self.wx, wy)
        tx, ty = px + self.dx, py + self.dy
        d = ImageDraw.Draw(img)
        c = mixc(BG, self.farbe, p)
        d.ellipse([px - 7, py - 7, px + 7, py + 7], outline=c, width=3)
        d.line([(px, py), (tx, ty)], fill=c, width=2)
        f = IN("semi", 28)
        tw = int(f.getlength(self.text) + 28)
        pl = rr(tw, 50, 12, (20, 22, 25), self.farbe, 2).copy()
        ImageDraw.Draw(pl).text((14, 9), self.text, font=f, fill=self.farbe + (255,))
        setze(img, pl, tx - (tw if self.dx < 0 else 0), ty - 25, p)


# ---------------------------------------------------------------
#  Linienquerschnitt (B4) und Formel (B5)
# ---------------------------------------------------------------
def querschnitt(img, t):
    t0, t1 = 11.9, 13.95
    if not (t0 <= t <= t1):
        return
    p = e_out((t - t0) / 0.25) * (1 - e_io((t - (t1 - 0.18)) / 0.18))
    PW_, PH_ = 790, 300
    lay = Image.new("RGBA", (PW_, PH_), (0, 0, 0, 0))
    lay.paste(rr(PW_, PH_, 16, PANEL, PANEL_RAND, 2), (0, 0))
    d = ImageDraw.Draw(lay)
    sp, _ = wort("QUERSCHNITT DER LINIE", IN("semi", 22), GRAU, sperr=2.2)
    setze(lay, sp, 24, 18)
    # Rechteck b x h im echten Verhaeltnis 0,42 : 0,2
    q = e_out((t - t0 - 0.15) / 0.4)
    x0, y0, RB, RH = 36, 80, 200, 95
    bw, bh = RB * q, RH * q
    if q > 0.02:
        d.rectangle([x0, y0 + RH - bh, x0 + bw, y0 + RH], fill=(255, 140, 52, 255))
        for k in range(0, int(bw) + RH, 16):
            d.line([(x0 + k, y0 + RH), (x0 + k - bh, y0 + RH - bh)],
                   fill=(214, 112, 36, 255), width=3)
        d.rectangle([x0 + bw, y0 + RH - bh, x0 + bw + RH, y0 + RH], fill=PANEL + (255,))
        d.rectangle([x0 - RH - 4, y0 + RH - bh, x0 - 1, y0 + RH], fill=PANEL + (255,))
    if q > 0.95:
        fb = BC("Bold", 36)
        d.line([(x0, y0 + RH + 18), (x0 + RB, y0 + RH + 18)], fill=WEISS + (255,), width=3)
        for xx in (x0, x0 + RB):
            d.line([(xx, y0 + RH + 8), (xx, y0 + RH + 28)], fill=WEISS + (255,), width=3)
        d.text((x0 + RB / 2, y0 + RH + 52), "b = 0,42 mm", font=fb, fill=WEISS + (255,),
               anchor="mm")
        d.line([(x0 + RB + 18, y0), (x0 + RB + 18, y0 + RH)], fill=WEISS + (255,), width=3)
        for yy in (y0, y0 + RH):
            d.line([(x0 + RB + 8, yy), (x0 + RB + 28, yy)], fill=WEISS + (255,), width=3)
        d.text((x0 + RB + 40, y0 + RH / 2), "h = 0,2 mm", font=fb, fill=WEISS + (255,),
               anchor="lm")
    # Formel rechts
    if t > t0 + 0.6:
        r = e_out((t - t0 - 0.6) / 0.25)
        fi = IN("bolditalic", 54)
        toks = (("Q", WEISS), (" = ", GRAU), ("b", WEISS), (" · ", GRAU),
                ("h", WEISS), (" · ", GRAU), ("v", ORANGE))
        x = PW_ - 34 - sum(fi.getlength(tk) for tk, _ in toks)
        x_formel = x
        for tok, c in toks:
            sp, _ = wort(tok, fi, c)
            setze(lay, sp, x, 92 + 14 * (1 - r), r)
            x += fi.getlength(tok)
        fl = IN("medium", 22)
        for i, zeile in enumerate(("Volumen pro Sekunde =", "Breite · Höhe · Speed")):
            sp, _ = wort(zeile, fl, GRAU)
            setze(lay, sp, x_formel + 4, 190 + i * 30, r)
    setze(img, lay, 70, 1200, p)


FORMEL_T0, FORMEL_T1 = 14.6, 20.95


def formel(img, t):
    if not (FORMEL_T0 <= t <= FORMEL_T1):
        return
    p = e_out((t - FORMEL_T0) / 0.25) * (1 - e_io((t - (FORMEL_T1 - 0.18)) / 0.18))
    PW_, PH_ = 790, 572
    lay = Image.new("RGBA", (PW_, PH_), (0, 0, 0, 0))
    lay.paste(rr(PW_, PH_, 18, PANEL, PANEL_RAND, 2), (0, 0))
    d = ImageDraw.Draw(lay)
    sp, _ = wort("VOLUMENSTROM", IN("semi", 22), ORANGE, sperr=2.2)
    setze(lay, sp, 26, 20)

    fi = IN("bolditalic", 66)
    fz = BC("SemiBold", 70)
    fe = BC("SemiBold", 40)
    zeilen = [
        (14.8, [("Q", fi, WEISS), (" = ", fi, GRAU), ("b", fi, WEISS), (" · ", fi, GRAU),
                ("h", fi, WEISS), (" · ", fi, GRAU), ("v", fi, ORANGE)]),
        (16.0, [("12", fz, ORANGE), (" = ", fi, GRAU), ("0,42", fz, WEISS), (" · ", fi, GRAU),
                ("0,2", fz, WEISS), (" · ", fi, GRAU), ("v", fi, ORANGE)]),
        (17.3, [("v", fi, ORANGE), (" = ", fi, GRAU), ("12", fz, ORANGE), (" / ", fi, GRAU),
                ("0,084", fz, WEISS)]),
        (18.7, [("v", fi, GRUEN), (" ≈ ", fz, GRUEN), ("143", BC("ExtraBold", 92), GRUEN),
                (" mm/s", fe, GRUEN)]),
    ]
    y = 74
    for zi, (tz, toks) in enumerate(zeilen):
        x = 30
        for k, (tok, f, c) in enumerate(toks):
            tw = tz + k * 0.07
            q = e_out((t - tw) / 0.18)
            if q > 0:
                sp, asc = wort(tok, f, c)
                base = y + 64 if zi < 3 else y + 84
                setze(lay, sp, x - 4, base - asc - 4 + 16 * (1 - q), q)
            x += f.getlength(tok)
        if zi == 0 and t > 15.2:
            r = e_out((t - 15.2) / 0.3)
            fl = IN("medium", 21)
            for lbl, lx in (("Volumen", 30), ("Linienbreite", 120), ("Schichthöhe", 262),
                            ("Speed", 396)):
                sp, _ = wort(lbl, fl, GRAU)
                setze(lay, sp, lx, y + 82, r)
        y += 120 if zi == 0 else 104
    # Ergebnis-Box
    if t > 19.0:
        q = e_back((t - 19.0) / 0.35, 1.2)
        bx0, by0 = 18, 74 + 120 + 104 + 104 - 10
        bw, bh = 470 * q, 112
        d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=14,
                            outline=GRUEN + (255,), width=4)
    if t > 19.5:
        r = e_out((t - 19.5) / 0.3)
        sp, _ = wort("vereinfacht: Linie als Rechteck gerechnet", IN("medium", 22), DUNKELGRAU)
        setze(lay, sp, 30, PH_ - 46, r)
    setze(img, lay, 70, 1010, p)


# ---------------------------------------------------------------
#  Bambu-Studio-Karte (B6) - Bezeichnungen aus dem echten Screenshot
# ---------------------------------------------------------------
_KARTE = None


def bambu_karte(img, t):
    global _KARTE
    t0, t1 = 21.45, 24.4
    if not (t0 <= t <= t1):
        return
    if _KARTE is None:
        # Eigener Aufruf statt V.settings_card: dort ist die Titelschrift fest
        # auf 38 px, und der echte Sektionsname laeuft damit aus der Karte.
        karte, _ = B.studio_card(840, [("Maximale Volumengeschwindigkeit", "12 mm³/s")],
                                 "Volumetrische Geschwindigkeitsbegrenzung",
                                 IN("regular", 29), IN("medium", 24), IN("semi", 31),
                                 IN("regular", 26), highlight=0)
        _KARTE, _ = P.with_shadow(karte, off=(6, 20), blur=26, alpha=105)
    p = e_out((t - t0) / 0.3) * (1 - e_io((t - (t1 - 0.18)) / 0.18))
    k = _KARTE
    s = 0.9 + 0.1 * p
    sp = k.resize((int(k.width * s), int(k.height * s)), Image.LANCZOS)
    setze_m(img, sp, 500, 1170 + 30 * (1 - p), p)


# ---------------------------------------------------------------
#  MERKE-Karte (B7)
# ---------------------------------------------------------------
M_T0 = 24.55


def _waerme():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W * 0.25) / W) ** 2 + ((yy - H * 0.82) / H) ** 2)
    k = np.clip(1 - d * 1.5, 0, 1) ** 2
    return k


WAERME = _waerme()


def merke(img, t):
    if t < M_T0:
        return img
    p = e_io((t - M_T0) / 0.5)
    a = np.asarray(img, np.float32)
    warm = np.array([120, 52, 18], np.float32)
    a = a + WAERME[..., None] * warm * 0.55 * p
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)

    if t > M_T0 + 0.15:
        q = e_back((t - M_T0 - 0.15) / 0.3)
        f = BC("Bold", 34)
        pw = int(f.getlength("MERKE") + 28)
        pl = rr(pw, 48, 8, ORANGE).copy()
        ImageDraw.Draw(pl).text((14, 4), "MERKE", font=f, fill=(20, 12, 6, 255))
        pl = pl.resize((max(int(pw * q), 2), max(int(48 * q), 2)), Image.LANCZOS)
        setze(img, pl, 62, 380)

    zeilen = [[("MEHR", "w"), ("SPEED", "w")],
              [("BRINGT", "w"), ("NUR", "w"), ("WAS,", "w")],
              [("WENN", "w"), ("DIE", "w"), ("DÜSE", "w")],
              [("MITKOMMT.", "g")]]
    f = BC("ExtraBold", 118)
    tw = M_T0 + 0.35
    for zi, z in enumerate(zeilen):
        x = 62
        for text, fk in z:
            q = e_out((t - tw) / 0.18)
            sp, _ = wort(text, f, FARBEN[fk])
            if q > 0:
                setze(img, sp, x - 4, 452 + zi * 118 + 22 * (1 - q) - 4, q)
            x += f.getlength(text) + f.getlength(" ")
            tw += 0.13

    # zwei Mini-Kacheln: falsch / richtig
    for k, (t_k, titel, unter, farbe, gut) in enumerate((
            (26.4, "300 mm/s eingestellt", "gedruckt: 143", ROT, False),
            (26.6, "12 mm³/s im Profil", "Speed folgt automatisch", GRUEN, True))):
        if t < t_k:
            continue
        q = e_out((t - t_k) / 0.25)
        kw, kh = 380, 170
        lay = rr(kw, kh, 16, PANEL, PANEL_RAND, 2).copy()
        ld = ImageDraw.Draw(lay)
        ld.ellipse([22, 22, 66, 66], fill=farbe + (255,))
        if gut:
            haken(ld, 33, 33, 22, (15, 30, 20, 255), 5)
        else:
            kreuz(ld, 35, 35, 18, (40, 10, 8, 255), 5)
        ld.text((22, 84), titel, font=BC("Bold", 38), fill=WEISS + (255,))
        ld.text((22, 126), unter, font=IN("medium", 24), fill=GRAU + (255,))
        setze(img, lay, 62 + k * 410, 980 + 20 * (1 - q), q)

    if t > 26.9:
        q = e_out((t - 26.9) / 0.3)
        sp, _ = wort("3D-DRUCK TIPPS", BC("Bold", 40), WEISS, sperr=3)
        d2 = ImageDraw.Draw(img)
        c = mixc(BG, ORANGE, q)
        d2.rectangle([62, 1226, 76, 1240], fill=c)
        setze(img, sp, 90, 1208, q)
    return img


# ---------------------------------------------------------------
#  Ablauf
# ---------------------------------------------------------------
UEBERSCHRIFTEN = [
    Ueberschrift(0.0, 3.0, [[("SPEED:", "w", -1), ("300", "o", -1), ("mm/s", "o", -1)],
                            [("GEDRUCKT:", "w", 1.45), ("143.", "r", 1.75)]]),
    Ueberschrift(3.0, 6.5, [[("GRÖSSTE", "w", 3.15), ("BREMSE:", "w", 3.35)],
                            [("DIE", "w", 3.55), ("DÜSE.", "o", 3.75)]]),
    Ueberschrift(6.5, 11.0, [[("SCHMILZT", "w", 6.65), ("NUR", "w", 6.85)],
                             [("12", "o", 7.1), ("mm³/s.", "o", 7.25)],
                             [("300", "r", 9.05), ("BRAUCHT", "w", 9.25), ("25.", "r", 9.5)]]),
    Ueberschrift(11.0, 14.0, [[("MEHR", "w", 11.15), ("SPEED", "w", 11.3), ("=", "d", 11.5)],
                              [("MEHR", "w", 11.7), ("VOLUMEN.", "o", 11.9)]]),
    Ueberschrift(14.0, 21.0, [[("WIE", "w", 14.15), ("SCHNELL", "w", 14.3)],
                              [("GEHT'S", "o", 14.5), ("WIRKLICH?", "o", 14.7)]]),
    Ueberschrift(21.0, 24.5, [[("BAMBU", "w", 21.15), ("STUDIO", "w", 21.3)],
                              [("BREMST", "g", 21.55), ("AUTOMATISCH.", "g", 21.75)]],
                 akzent=GRUEN),
]

MESSWERTE = [
    Messwert(70, 1190, 385, "EINGESTELLT", "mm/s", ORANGE, [(-1, 300), (0, 300)],
             -1.0, 3.05, balken=(300, None)),
    Messwert(475, 1190, 385, "GEDRUCKT", "mm/s", ROT, [(1.45, 0), (2.25, 143)],
             1.35, 3.05, balken=(300, None), plakette=(2.3, "−52 %", ROT)),
    Messwert(70, 1190, 385, "SCHMILZT MAX.", "mm³/s", ORANGE, [(7.1, 0), (7.8, 12)],
             7.0, 10.95, balken=(25.2, 12)),
    Messwert(475, 1190, 385, "BEDARF BEI 300", "mm³/s", ROT, [(9.05, 0), (9.85, 25.2)],
             8.95, 10.95, balken=(25.2, 12), plakette=(9.95, "×2,1", ROT), dez=1),
    Messwert(70, 1360, 790, "GEDRUCKT WIRD MIT", "mm/s", GRUEN, [(21.8, 0), (22.5, 143)],
             21.7, 24.45, balken=(300, 143), haken_t=22.6),
]

HINWEISE = [
    Hinweis("Schmelzzone", BORE_R, 560, 170, -70, 3.95, 6.35, ORANGE),
    Hinweis("Heizpatrone", PATRONE[0], PATRONE[1] + 30, 40, 200, 4.35, 6.35, GRAU),
    Hinweis("noch fest", CXW, 0, 190, 40, 9.6, 10.9, ROT,
            welt_y=lambda t: mix(468, 700, e_io(ueberlast(t)))),
    Hinweis("Linie reisst ab", 230, Y_BETT - 12, 20, 92, 9.9, 10.9, ROT),
]


def v_pfeil(img, t):
    """Pfeil 'v' entlang der Linie in B4."""
    t0, t1 = 12.1, 13.9
    if not (t0 <= t <= t1):
        return
    p = e_out((t - t0) / 0.3) * (1 - e_io((t - (t1 - 0.15)) / 0.15))
    a = w2s(t, 420, Y_BETT + 70)
    b = w2s(t, 420 - 300 * p, Y_BETT + 70)
    d = ImageDraw.Draw(img)
    c = mixc(BG, ORANGE, p)
    pfeil(d, a, b, c, 5, 22)
    d.text((b[0] - 10, b[1] + 14), "v", font=IN("bolditalic", 54), fill=c)


def tag(img, t):
    """Kleine Kennung oben links, wie 'LWF · FEHLER'."""
    d = ImageDraw.Draw(img)
    d.rectangle([60, 160, 72, 172], fill=ORANGE)
    sp, _ = wort("3D-DRUCK TIPPS  ·  SPEED", IN("semi", 24), GRAU, sperr=2.6)
    setze(img, sp, 84, 150)


def _rand():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2)
    return np.clip((v - 0.30) / 0.35, 0, 1) ** 1.5


RAND = _rand()


def rot_puls(img, t):
    """Kurzer roter Rand, wenn die 143 faellt - der Moment, in dem der
       Zuschauer merkt, dass etwas nicht stimmt."""
    if not (1.75 <= t <= 2.6):
        return img
    q = 1 - e_out((t - 1.75) / 0.85)
    a = np.asarray(img, np.float32)
    a = a + RAND[..., None] * np.array([150, 18, 10], np.float32) * q
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def frame(t):
    img = HG.copy()
    alpha_g = 1 - e_io((t - M_T0) / 0.45)
    grafik(img, t, alpha_g)
    img.paste(BLENDE, (0, 0), BLENDE)
    img = rot_puls(img, t)
    v_pfeil(img, t)
    for h in HINWEISE:
        h.draw(img, t)
    for u in UEBERSCHRIFTEN:
        u.draw(img, t)
    for m in MESSWERTE:
        m.draw(img, t)
    querschnitt(img, t)
    formel(img, t)
    bambu_karte(img, t)
    img = merke(img, t)
    tag(img, t)
    return img


# ---------------------------------------------------------------
def test(zeiten=None):
    zeiten = zeiten or [0.0, 2.6, 4.8, 7.9, 10.2, 12.9, 15.5, 19.8,
                        22.8, 25.0, 26.0, 27.8]
    bogen = Image.new("RGB", (270 * 6, 480 * 2))
    for i, z in enumerate(zeiten):
        bogen.paste(frame(z).resize((270, 480), Image.LANCZOS),
                    ((i % 6) * 270, (i // 6) * 480))
    bogen.save(os.path.join(HIER, "..", ".work", "dunkel_test.png"))
    print("Kontaktbogen: .work/dunkel_test.png")


def einzel(t):
    frame(t).save(os.path.join(HIER, "..", ".work", f"dunkel_{t:.1f}.png"))


def render(a=0, b=None):
    os.makedirs(FRAMES, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    n = int(DUR * FPS)
    b = n if b is None else min(b, n)
    for k in range(a, b):
        frame(k / FPS).save(f"{FRAMES}/f{k:04d}.png")
        if k % 30 == 0:
            print(f"Frame {k}/{n}", flush=True)


def mux():
    ziel = os.path.join(OUT_DIR, "speed_volumen.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
                    "-i", f"{FRAMES}/f%04d.png", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", ziel], check=True)
    print("fertig:", ziel)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "test"
    if cmd == "test":
        test()
    elif cmd == "einzel":
        einzel(float(sys.argv[2]))
    elif cmd == "render":
        render(*(int(x) for x in sys.argv[2:4]))
    elif cmd == "mux":
        mux()
