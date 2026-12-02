#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Instagram-Reel 'Kanal-Vorschau': lautlose Problem-Loesung-Schleife.

Drei Druckfehler, jeder sackt kurz sichtbar ab, steht still, wird
weggewischt. Danach stehen alle drei Loesungen nebeneinander, am Ende
Zeichen und Rhythmus - und das letzte Bild blendet in das erste, damit
der Loop nahtlos weiterlaeuft.

  python reel.py test          Kontaktbogen der Schluesselmomente
  python reel.py render        alle Frames + MP4
"""
import os, sys, math, subprocess
import numpy as np
from PIL import Image, ImageDraw
import kinetic as K
import parts as P
import printer as PR
import video as V

W, H, FPS = K.W, K.H, 30
DUR = 10.0
SEG = 2.0                         # 120 BPM: jeder Abschnitt = 4 Schlaege
SIM_Y = int(H * 0.46)
SIM_B = 1000
# Ausschnitt Duese-Teil-Bett im 760x820-Simulationsbild. Der ganze Drucker
# waere auf dem Handy zu klein, der Fehler ist die Botschaft.
ZUSCHNITT = (70, 250, 600, 700)

# Problem sackt ab, steht still, wird weggewischt, Loesung laeuft weiter
T_SACK, T_WISCH0, T_WISCH1 = 0.45, 0.75, 1.05
T_PILLE = 1.15

# (Problem, Loesung, p-Bereich Problem, p-Bereich Loesung)
PAARE = [
    ("ueberhang", "kuehlung", (0.34, 0.62), (0.20, 0.60)),
    ("reisen", "rueckzug", (0.30, 0.78), (0.22, 0.78)),
    ("warp", "umrandung", (0.20, 0.70), (0.20, 0.62)),
]
SLOTS = [0.20, 0.50, 0.80]
SLOT_B = 310

OUT_DIR = "../videos/insta_kanal_vorschau"
FRAMES = "../.work/reel_frames"

V.DEKO = "zahnrad"
_PILLE = None
_PILLE_KLEIN = None
_ZEICHEN = None


def _ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _lerp(a, b, x):
    return a + (b - a) * x


def sim(mode, p, breite):
    roh_ = PR.frame(mode, p, 1.0).crop(ZUSCHNITT)
    roh_ = skaliert(roh_, breite / roh_.width)
    sh, _ = P.with_shadow(roh_, off=(0, 18), blur=26, alpha=70)
    return sh


def setze(img, s, cx, cy, alpha=1.0):
    if alpha < 0.999:
        s = s.copy()
        s.putalpha(s.getchannel("A").point(lambda v: int(v * alpha)))
    img.paste(s, (int(cx - s.width / 2), int(cy - s.height / 2)), s)


def skaliert(s, f):
    return s.resize((max(int(s.width * f), 2), max(int(s.height * f), 2)),
                    Image.LANCZOS)


def grund(t):
    """Hintergrund mit den zwei unscharfen Deko-Zahnraedern."""
    img = K.background().convert("RGBA")
    for el in (V.RotEl(V.gear(560, (219, 219, 219), 14, grad=False,
                              shadow=False, blur=16), 22, 148,
                       t0=-1.0, dur=0.01, spin=8.0),
               V.RotEl(V.gear(700, (223, 223, 223), 12, grad=False,
                              shadow=False, blur=20), 1058, 1748,
                       t0=-1.0, dur=0.01, spin=-6.0, rot0=12.0)):
        el.draw(img, t)
    return img


def fortschritt(img, aktiv, lokal):
    """Drei Punkte oben als wortloser Kapitelzaehler. Der aktive Punkt
       zieht sich zur Pille auseinander."""
    d = ImageDraw.Draw(img)
    y = int(H * 0.165)
    r = 15
    breit = 44 * _ease_io(lokal / 0.3)
    gesamt = 3 * 2 * r + 2 * 30 + breit
    x = W / 2 - gesamt / 2
    for i in range(3):
        w = 2 * r + (breit if i == aktiv else 0)
        farbe = K.INK if i <= aktiv else (200, 200, 200)
        d.rounded_rectangle([x, y - r, x + w, y + r], radius=r,
                            fill=farbe + (255,))
        x += w + 30


def pille(img, lokal, cx, cy, klein=False):
    global _PILLE, _PILLE_KLEIN
    if _PILLE is None:
        _PILLE = V.pill_sprite("gefixt", "check", size=52)
        _PILLE_KLEIN = V.pill_sprite("gefixt", "check", size=34)
    if lokal <= 0:
        return
    p = min(lokal / 0.34, 1.0)
    sc = 0.55 + 0.45 * K.ease_out_back(p, 1.4)
    s = skaliert(_PILLE_KLEIN if klein else _PILLE, sc)
    setze(img, s, cx, cy + 26 * (1 - p), min(1.0, p / 0.4))


def wisch(a, b, x):
    """Schraeger Wisch: links der Kante die Loesung, rechts das Problem.
       Die dunkle Kante gibt dem Auge etwas, dem es folgen kann."""
    neig = int(H * math.tan(math.radians(12)))
    kante = _lerp(-neig, W + neig, x)
    maske = Image.new("L", (W, H), 0)
    ImageDraw.Draw(maske).polygon(
        [(0, 0), (kante + neig, 0), (kante, H), (0, H)], fill=255)
    out = Image.composite(b, a, maske)
    d = ImageDraw.Draw(out)
    d.line([(kante + neig, 0), (kante, H)], fill=K.INK + (255,), width=10)
    return out


def zoom(img, f):
    if abs(f - 1.0) < 0.001:
        return img
    g = skaliert(img, f)
    x, y = (g.width - W) // 2, (g.height - H) // 2
    return g.crop((x, y, x + W, y + H))


# ---------------------------------------------------------
def bild_paar(t, i):
    """Abschnitt i: Problem -> Wisch -> Loesung."""
    lok = t - i * SEG
    prob, loes, (a0, a1), (b0, b1) = PAARE[i]

    pa = _lerp(a0, a1, _ease_io(lok / T_SACK))
    pb = _lerp(b0, b1, min(max((lok - T_WISCH0) / (SEG - T_WISCH0), 0), 1))

    basis = grund(t)
    fortschritt(basis, i, lok)

    def mit(mode, p):
        img = basis.copy()
        setze(img, sim(mode, p, SIM_B), W // 2, SIM_Y)
        return img

    if lok < T_WISCH0:
        img = mit(prob, pa)
    elif lok < T_WISCH1:
        x = _ease_io((lok - T_WISCH0) / (T_WISCH1 - T_WISCH0))
        img = wisch(mit(prob, pa), mit(loes, pb), x)
    else:
        img = mit(loes, pb)

    pille(img, lok - T_PILLE, W // 2, int(H * 0.75))
    # Snap: jeder Abschnitt setzt mit einem kleinen Ruck ein
    punch = 1.0 + 0.05 * (1 - _ease_io(lok / 0.28))
    return zoom(img, punch)


def bild_reihe(t):
    """Alle drei Loesungen fahren nebeneinander."""
    lok = t - 3 * SEG
    img = grund(t)
    fortschritt(img, 2, 1.0)
    enden = [(m, b1) for _, m, _, (_, b1) in PAARE]

    for k, (mode, p) in enumerate(enden):
        cx = int(W * SLOTS[k])
        if k == 2:
            # die zuletzt gezeigte Loesung schrumpft in ihren Platz
            x = K.ease_out_cubic(min(lok / 0.55, 1.0))
            s = sim(mode, p, _lerp(SIM_B, SLOT_B, x))
            setze(img, s, _lerp(W // 2, cx, x), SIM_Y)
        else:
            t0 = 0.25 + 0.12 * k
            if lok < t0:
                continue
            q = min((lok - t0) / 0.42, 1.0)
            br = SLOT_B * (0.5 + 0.5 * K.ease_out_back(q, 1.2))
            setze(img, sim(mode, p, br), cx, SIM_Y + 120 * (1 - q),
                  min(1.0, q / 0.3))
        pille(img, lok - (0.80 + 0.12 * k), cx, int(H * 0.62), klein=True)
    return zoom(img, 1.0 + 0.02 * _ease_io(lok / SEG))


def bild_ende(t):
    """Zeichen, Kanalname, Rhythmus. Die Reihe zieht nach oben weg."""
    global _ZEICHEN
    lok = t - 4 * SEG
    img = grund(t)

    raus = _ease_io(lok / 0.40)
    if raus < 1.0:
        for k, (_, mode, _, (_, b1)) in enumerate(PAARE):
            s = sim(mode, b1, SLOT_B * (1 - 0.3 * raus))
            setze(img, s, int(W * SLOTS[k]), SIM_Y - 260 * raus, 1 - raus)

    if _ZEICHEN is None:
        _ZEICHEN = P.mark_sprite(360, K.ACCENT, pointed=False)
    if lok > 0.18:
        q = min((lok - 0.18) / 0.55, 1.0)
        z = skaliert(_ZEICHEN, 0.3 + 0.7 * K.ease_out_back(q, 1.3))
        z = z.rotate(-90 * (1 - K.ease_out_cubic(q)) - 6 * (lok - 0.18),
                     resample=Image.BICUBIC)
        setze(img, z, W // 2, int(H * 0.40), min(1.0, q / 0.3))

    for text, y, gew, gr, farbe, t0, seed in (
            ("3D-Druck Tipps", 0.575, "black", 124, K.INK, 0.55, 1),
            ("Di · Do · So · 19:30", 0.640, "medium", 64, (120, 120, 120), 0.85, 2)):
        if lok > t0:
            el = K.TextElement(K.Line([K.Run(text, gew, gr, color=farbe)],
                                      int(H * y)),
                               t0=t0, mode="letter" if gew == "black" else "word",
                               span=0.24, dur=0.22, order="random" if gew == "black" else "ltr",
                               seed=seed)
            el.draw(img, lok)
    return img


def roh(t):
    if t < 3 * SEG:
        return bild_paar(t, int(t // SEG))
    if t < 4 * SEG:
        return bild_reihe(t)
    return bild_ende(t)


def mit_blur(t):
    """Motion Blur nur dort, wo es sich schnell bewegt: Einfahren der
       Reihe und Abgang. Sonst bleibt das Bild scharf und billig."""
    # Der Wisch bleibt bewusst scharf: gemittelt ergab er fuenf parallele
    # Kanten statt einer verwischten.
    schnell = (3 * SEG <= t <= 3 * SEG + 0.6
               or 4 * SEG <= t <= 4 * SEG + 0.45)
    if not schnell:
        return roh(t).convert("RGB")
    acc = None
    offs = (-1 / 75, -1 / 150, 0.0, 1 / 150, 1 / 75)
    for o in offs:
        a = np.asarray(roh(max(t + o, 0.0)).convert("RGB"), dtype=np.float32)
        acc = a if acc is None else acc + a
    return Image.fromarray((acc / len(offs)).astype(np.uint8))


_START = None


def frame(t):
    """Letzte 0,35 s blenden in Bild 0 - der Loop setzt ohne Sprung neu ein."""
    global _START
    img = mit_blur(t)
    if t >= DUR - 0.35:
        if _START is None:
            _START = mit_blur(0.0)
        a = (t - (DUR - 0.35)) / 0.35
        img = Image.blend(img, _START, _ease_io(a))
    return img


# ---------------------------------------------------------
def test():
    zeiten = [0.10, 0.60, 0.90, 1.60, 2.60, 2.90, 3.60, 4.60, 4.90, 5.60,
              6.35, 7.40, 8.40, 9.30, 9.90, 0.0]
    bilder = [frame(z).resize((270, 480), Image.LANCZOS) for z in zeiten]
    bogen = Image.new("RGB", (270 * 8, 480 * 2), "white")
    for k, b in enumerate(bilder):
        bogen.paste(b, ((k % 8) * 270, (k // 8) * 480))
    bogen.save("../.work/reel_test.png")
    print("Kontaktbogen: .work/reel_test.png")


def render():
    os.makedirs(FRAMES, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    n = int(DUR * FPS)
    for k in range(n):
        frame(k / FPS).save(f"{FRAMES}/f{k:04d}.png")
        if k % 30 == 0:
            print(f"Frame {k}/{n}", flush=True)
    ziel = f"{OUT_DIR}/kanal_vorschau.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
                    "-i", f"{FRAMES}/f%04d.png", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", ziel], check=True)
    print("fertig:", ziel)


if __name__ == "__main__":
    {"test": test, "render": render}[sys.argv[1] if len(sys.argv) > 1 else "test"]()
