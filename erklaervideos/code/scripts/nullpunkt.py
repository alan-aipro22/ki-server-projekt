#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
'Vom Nullpunkt' - lautloser Motion-Graphics-Reel, dunkel, mit Glow.

  A  0.0-1.0  ein gluehender Punkt atmet, eine Druckwelle laeuft aus
  B  1.0-3.2  der Punkt wird zur Duese und zieht die erste Schicht
  C  3.2-6.2  eine gedrehte Sechseck-Vase waechst Schicht fuer Schicht, 3D
  D  6.2-7.0  fertig, Lichtwelle laeuft hoch, Blitz
  E  7.0-9.4  SCHICHT / FUER / SCHICHT wird selbst zeilenweise 'gedruckt'
  F  9.4-11.0 die Schrift zerfaellt in Partikel, die in den Punkt fliegen
             -> letztes Bild = erstes Bild, der Loop springt nicht

  python nullpunkt.py test     Kontaktbogen
  python nullpunkt.py render   Frames + MP4
"""
import os, sys, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import kinetic as K

W, H, FPS = 1080, 1920, 30
DUR = 11.0
SS = 2                                   # Supersampling fuer glatte Linien
CX, CY = W / 2, H * 0.47

# Palette: tiefes Schwarzblau, Glut, Eis
GLUT = np.array([255, 116, 42], np.float32)
WEISS = np.array([255, 240, 225], np.float32)
EIS = np.array([150, 185, 255], np.float32)

OUT_DIR = "../videos/insta_nullpunkt"
FRAMES = "../.work/nullpunkt_frames"


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def e_io(x):
    x = clamp(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def e_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def mix(a, b, x):
    return a + (b - a) * x


def farbe(c, hell=1.0):
    c = np.clip(np.asarray(c, np.float32) * hell, 0, 255)
    return tuple(int(v) for v in c)


# ---------------------------------------------------------------
#  Hintergrund: radialer Verlauf, vorberechnet
# ---------------------------------------------------------------
def _hintergrund():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - CX) / W) ** 2 + ((yy - CY) / H * 0.9) ** 2)
    k = np.clip(1 - d * 1.6, 0, 1) ** 1.8
    innen = np.array([16, 18, 30], np.float32)
    aussen = np.array([3, 3, 6], np.float32)
    return aussen + (innen - aussen) * k[..., None]


BG = _hintergrund()


# ---------------------------------------------------------------
#  3D: gedrehte Sechseck-Vase
# ---------------------------------------------------------------
N_LAGEN = 36
V_HOEHE = 640


def lage(k):
    """Sechs Eckpunkte (x, y, z) der Schicht k."""
    u = k / (N_LAGEN - 1)
    y = -V_HOEHE / 2 + u * V_HOEHE
    r = 200 + 80 * math.sin(math.pi * (0.15 + 0.85 * u))
    dreh = u * math.radians(55)
    return [(r * math.cos(dreh + j * math.pi / 3), y,
             r * math.sin(dreh + j * math.pi / 3)) for j in range(6)]


def projiziere(p, phi, theta=0.40, f=1700):
    x, y, z = p
    xr = x * math.cos(phi) + z * math.sin(phi)
    zr = -x * math.sin(phi) + z * math.cos(phi)
    yr = y * math.cos(theta) - zr * math.sin(theta)
    zt = y * math.sin(theta) + zr * math.cos(theta)
    s = f / (f + zt)
    return CX + xr * s, CY - yr * s, zt


def kamera(t):
    """Drehwinkel der Kamera. In D beschleunigt sie."""
    phi = 0.42 * t
    if t > 6.2:
        phi += 1.6 * e_io((t - 6.2) / 0.8) ** 2
    return phi


def punkt_auf_lage(k, s, phi):
    """Position auf dem Umfang von Schicht k, s = 0..1."""
    ecken = lage(k)
    s = clamp(s) * 6
    j = min(int(s), 5)
    f = s - j
    a, b = ecken[j], ecken[(j + 1) % 6]
    p = tuple(a[i] + (b[i] - a[i]) * f for i in range(3))
    return projiziere(p, phi)


# Zeitplan des Drucks: Schicht 0 in B, Rest in C
T_B0, T_B1 = 1.30, 3.20
T_C1 = 6.20


def druckstand(t):
    """(aktuelle Schicht, Anteil des Umfangs) - oder None vor B."""
    if t < T_B0:
        return None
    if t < T_B1:
        return 0, e_io((t - T_B0) / (T_B1 - T_B0))
    x = clamp((t - T_B1) / (T_C1 - T_B1)) * (N_LAGEN - 1)
    k = min(int(x) + 1, N_LAGEN - 1)
    return k, (1.0 if x >= N_LAGEN - 1 else x - int(x))


def duese(t):
    """Bildschirmposition der Duese."""
    phi = kamera(t)
    st = druckstand(t)
    if st is None:
        if t < 1.0:
            return CX, CY
        ziel = punkt_auf_lage(0, 0.0, phi)
        x = e_io((t - 1.0) / (T_B0 - 1.0))
        return mix(CX, ziel[0], x), mix(CY, ziel[1], x)
    k, s = st
    x, y, _ = punkt_auf_lage(k, s, phi)
    return x, y


# ---------------------------------------------------------------
#  Zeichnen
# ---------------------------------------------------------------
def leinwand():
    return Image.new("RGB", (W * SS, H * SS), (0, 0, 0))


def linie(d, a, b, c, breite):
    d.line([(a[0] * SS, a[1] * SS), (b[0] * SS, b[1] * SS)], fill=c,
           width=max(1, int(breite * SS)))


def scheibe(d, x, y, r, c):
    d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=c)


def ring(d, x, y, r, c, breite):
    d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS],
              outline=c, width=max(1, int(breite * SS)))


def schichtfarbe(alter, welle=0.0):
    """Frisch gedruckt = Glut, kuehlt ueber sechs Schichten zu Eis ab."""
    heiss = clamp(1 - alter / 6.0)
    c = EIS + (GLUT - EIS) * heiss
    return c * (1 + 1.4 * welle)


def zeichne_vase(d, t, bis_k, bis_s, phi, welle_pos=None):
    for k in range(bis_k + 1):
        ecken = [projiziere(p, phi) for p in lage(k)]
        alter = (bis_k - k) + (1 - bis_s if k < bis_k else 0)
        welle = 0.0
        if welle_pos is not None:
            welle = math.exp(-((k / (N_LAGEN - 1) - welle_pos) ** 2) / 0.006)
        grund = schichtfarbe(alter, welle)
        n_seg = 6 if k < bis_k else int(bis_s * 6)
        for j in range(n_seg + (1 if k == bis_k and bis_s < 1 else 0)):
            a = ecken[j]
            if k == bis_k and j == n_seg:
                b = punkt_auf_lage(k, bis_s, phi)
            else:
                b = ecken[(j + 1) % 6]
            tiefe = (a[2] + b[2]) / 2
            hell = mix(1.0, 0.16, clamp((tiefe + 260) / 520))
            breite = 4.2 if alter < 1.5 else 2.6
            linie(d, a, b, farbe(grund, hell), breite)


def funken(d, t):
    """Kurze Glutstreifen, die von der Duese wegspringen."""
    rnd = np.random.default_rng(7)
    vs = rnd.uniform(-1, 1, (400, 2)) * np.array([520, 360]) + [0, -260]
    for i in range(400):
        tb = T_B0 + i * 0.012
        alter = t - tb
        if alter < 0 or alter > 0.42 or tb > T_C1:
            continue
        x0, y0 = duese(tb)
        vx, vy = vs[i]
        x = x0 + vx * alter
        y = y0 + vy * alter + 900 * alter * alter
        x1 = x - vx * 0.02
        y1 = y - (vy + 1800 * alter) * 0.02
        hell = (1 - alter / 0.42) ** 1.5
        linie(d, (x1, y1), (x, y), farbe(GLUT, hell), 2.0)


def zeichne_punkt(d, x, y, r):
    scheibe(d, x, y, r * 2.4, farbe(GLUT, 0.55))
    scheibe(d, x, y, r, farbe(WEISS))


# ---------------------------------------------------------------
#  Schrift: SCHICHT / FUER / SCHICHT
# ---------------------------------------------------------------
def _schriftmaske():
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for text, y, gr in (("SCHICHT", 0.395, 196), ("FÜR", 0.497, 196),
                        ("SCHICHT", 0.599, 196)):
        f = K.F("black", gr)
        d.text((W / 2, H * y), text, font=f, fill=255, anchor="mm")
    a = np.asarray(m, np.float32) / 255.0
    # Schichtlinien wie beim echten Druck: jede neunte Zeile dunkler
    rillen = np.ones(H, np.float32)
    rillen[::9] = 0.35
    return a * rillen[:, None]


SCHRIFT = _schriftmaske()
_zeilen = np.where(SCHRIFT.max(axis=1) > 0.1)[0]
S_OBEN, S_UNTEN = int(_zeilen.min()), int(_zeilen.max())
_spalten = np.where(SCHRIFT.max(axis=0) > 0.1)[0]
S_LINKS, S_RECHTS = int(_spalten.min()), int(_spalten.max())

T_E0, T_E1 = 7.05, 8.75


def schrift_kante(t):
    """Bildzeile, bis zu der die Schrift von unten her gedruckt ist."""
    x = e_io((t - T_E0) / (T_E1 - T_E0))
    return S_UNTEN + 2 - (S_UNTEN - S_OBEN + 4) * x


def schrift_emission(t, deckung=1.0):
    kante = schrift_kante(t)
    zeilen = np.arange(H, dtype=np.float32)
    da = (zeilen >= kante).astype(np.float32)
    heiss = np.clip(1 - (zeilen - kante) / 70.0, 0, 1) * da
    c = WEISS[None, :] + (GLUT - WEISS)[None, :] * heiss[:, None]
    puls = 1.0 + 0.08 * math.sin(t * 5.0) if t > T_E1 else 1.0
    # 0.78: bei voller Helligkeit ueberstrahlt der Bloom die Buchstaben
    return SCHRIFT[..., None] * (da[:, None] * c * puls * deckung * 0.78)[:, None, :]


def _partikel():
    rnd = np.random.default_rng(3)
    ys, xs = np.where(SCHRIFT > 0.5)
    wahl = rnd.choice(len(xs), 4200, replace=False)
    return np.stack([xs[wahl], ys[wahl]], 1).astype(np.float32), rnd.uniform(0, 1, 4200)


PART, PART_ZUFALL = _partikel()
T_F0, T_F1 = 9.40, 10.70


def partikel_emission(t):
    u = e_io((t - T_F0) / (T_F1 - T_F0))
    rel = PART - np.array([CX, CY], np.float32)
    # Partikel loesen sich gestaffelt, aussen zuerst
    verz = PART_ZUFALL * 0.25
    uu = np.clip((u - verz) / (1 - verz), 0, 1)
    uu = uu * uu * (3 - 2 * uu)
    th = 2.6 * uu * np.sign(rel[:, 0] + 1e-3)
    c, s = np.cos(th), np.sin(th)
    rx = (rel[:, 0] * c - rel[:, 1] * s) * (1 - uu)
    ry = (rel[:, 0] * s + rel[:, 1] * c) * (1 - uu)
    xs = np.clip((CX + rx).astype(int), 0, W - 2)
    ys = np.clip((CY + ry).astype(int), 0, H - 2)
    e = np.zeros((H, W, 3), np.float32)
    hell = 0.55 + 0.45 * uu
    col = WEISS[None, :] * (1 - uu[:, None]) + GLUT[None, :] * uu[:, None]
    # 2x2 statt Einzelpixel: einzelne Pixel lesen sich als Ausblenden,
    # nicht als Zerbrechen
    v = col * hell[:, None] * 1.7
    for dy in (0, 1):
        for dx in (0, 1):
            np.add.at(e, (ys + dy, xs + dx), v)
    return e


# ---------------------------------------------------------------
#  Bild zusammensetzen
# ---------------------------------------------------------------
def emission(t):
    """Alles, was leuchtet, als RGB-Array 0..255+ in Bildgroesse."""
    lw = leinwand()
    d = ImageDraw.Draw(lw)
    extra = None

    if t < 1.0 or t >= T_F1:
        # A und Ende: der Punkt. Am Ende waechst er aus den Partikeln nach.
        r = 6.0 + 1.6 * math.sin(2 * math.pi * t / 1.0) if t < 1.0 else 6.0
        if t >= T_F1:
            r *= e_out((t - T_F1) / 0.25)
        zeichne_punkt(d, CX, CY, r)
        if 0.25 < t < 1.0:
            q = e_out((t - 0.25) / 0.7)
            ring(d, CX, CY, 20 + 360 * q, farbe(GLUT, 0.9 * (1 - q)), 3)

    if 1.0 <= t < 7.0:
        phi = kamera(t)
        st = druckstand(t)
        if st is not None:
            k, s = st
            welle = None
            if t > T_C1:
                welle = -0.1 + 1.25 * e_io((t - T_C1) / 0.7)
            zeichne_vase(d, t, k, s, phi, welle)
        nx, ny = duese(t)
        if t < T_C1:
            funken(d, t)
            zeichne_punkt(d, nx, ny, 7.0)

    klein = np.asarray(lw.resize((W, H), Image.BOX), np.float32)

    if T_E0 <= t < T_F0 + 0.25:
        deck = 1 - e_io((t - T_F0) / 0.25) if t > T_F0 else 1.0
        klein = klein + schrift_emission(t, deck)
        # Druckkopf faehrt auf der Kante hin und her
        if t < T_E1:
            kante = schrift_kante(t)
            hin = abs(((t - T_E0) * 2.6) % 2 - 1)
            x = S_LINKS + (S_RECHTS - S_LINKS) * hin
            extra = (x, kante)

    if T_F0 <= t < T_F1 + 0.1:
        klein = klein + partikel_emission(t)

    if extra is not None:
        lw2 = Image.new("RGB", (W, H))
        # Leinwand hier in Bildgroesse, die Zeichenhelfer rechnen aber mit SS
        zeichne_punkt(ImageDraw.Draw(lw2), extra[0] / SS, extra[1] / SS,
                      6.5 / SS)
        klein = klein + np.asarray(lw2, np.float32)

    return klein


def hud(img, t):
    """Kleiner Schichtzaehler waehrend des Drucks - Showreel-Gefuehl,
       sagt aber auch lautlos, was passiert."""
    st = druckstand(t)
    if st is None or t > 6.6:
        return
    k, _ = st
    a = clamp((t - 1.4) / 0.4) * clamp((6.6 - t) / 0.3)
    d = ImageDraw.Draw(img)
    f = K.F("medium", 34)
    text = f"SCHICHT  {k + 1:02d} / {N_LAGEN}"
    farbe_ = tuple(int(v * a) for v in (120, 138, 180))
    d.text((W / 2, H * 0.80), text, font=f, fill=farbe_, anchor="mm")


def hud_ende(img, t):
    if not (8.85 < t < T_F0 + 0.3):
        return
    a = clamp((t - 8.85) / 0.35) * (1 - clamp((t - T_F0) / 0.3))
    d = ImageDraw.Draw(img)
    f = K.F("semi", 46)
    d.text((W / 2, H * 0.70), "3D-Druck Tipps", font=f,
           fill=tuple(int(v * a) for v in (150, 170, 215)), anchor="mm")


def frame(t):
    t = t % DUR
    e = emission(t)
    e8 = Image.fromarray(np.clip(e, 0, 255).astype(np.uint8))
    nah = np.asarray(e8.filter(ImageFilter.GaussianBlur(7)), np.float32)
    weit = np.asarray(e8.resize((W // 4, H // 4), Image.BILINEAR)
                      .filter(ImageFilter.GaussianBlur(12))
                      .resize((W, H), Image.BILINEAR), np.float32)
    out = BG + e + 0.85 * nah + 1.5 * weit

    # Blitz am Ende von D
    if 6.85 < t < 7.12:
        q = 1 - abs((t - 6.98) / 0.14)
        out = out + 255 * clamp(q) * 1.9

    out = 255 * (1 - np.exp(-np.clip(out, 0, None) / 210.0)) * 1.12
    rnd = np.random.default_rng(int(t * FPS))
    out = out + rnd.normal(0, 2.6, (H, W, 1)).astype(np.float32)

    # Ruck beim Schnitt auf die Schrift
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    if T_E0 - 0.05 <= t < T_E0 + 0.30:
        f = 1 + 0.06 * (1 - e_out((t - T_E0 + 0.05) / 0.35))
        g = img.resize((int(W * f), int(H * f)), Image.BILINEAR)
        x, y = (g.width - W) // 2, (g.height - H) // 2
        img = g.crop((x, y, x + W, y + H))
    hud(img, t)
    hud_ende(img, t)
    return img


# ---------------------------------------------------------------
def test():
    zeiten = [0.0, 0.55, 1.6, 2.6, 3.8, 5.0, 6.0, 6.55,
              6.95, 7.6, 8.3, 9.1, 9.7, 10.2, 10.6, 10.95]
    bogen = Image.new("RGB", (270 * 8, 480 * 2))
    for i, z in enumerate(zeiten):
        bogen.paste(frame(z).resize((270, 480), Image.LANCZOS),
                    ((i % 8) * 270, (i // 8) * 480))
    bogen.save("../.work/nullpunkt_test.png")
    print("Kontaktbogen: .work/nullpunkt_test.png")


def render():
    os.makedirs(FRAMES, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    n = int(DUR * FPS)
    for k in range(n):
        frame(k / FPS).save(f"{FRAMES}/f{k:04d}.png")
        if k % 30 == 0:
            print(f"Frame {k}/{n}", flush=True)
    ziel = f"{OUT_DIR}/nullpunkt.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
                    "-i", f"{FRAMES}/f%04d.png", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", ziel], check=True)
    print("fertig:", ziel)


if __name__ == "__main__":
    {"test": test, "render": render}[sys.argv[1] if len(sys.argv) > 1 else "test"]()
