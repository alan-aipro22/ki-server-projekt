#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Schematischer Bambu A1 mini in der Frontansicht, animierbar.

Zeigt, was eine Slicer-Einstellung am echten Drucker bewirkt:
Duesenfahrt, Z-Hop, Faeden beim Reisen, Luefter-Anstroemung am Ueberhang.
Bewusst flach gezeichnet, damit es zum Typo-Look des Videos passt.
"""
import math
from PIL import Image, ImageDraw, ImageFilter
import parts as P

# ---- Leinwand und Geometrie (in Leinwand-Pixeln) ----
CW, CH = 760, 820

BASE = (60, 690, 700, 800)          # Sockel
SCREEN = (556, 706, 684, 772)       # Display am Sockel
COL = (470, 110, 566, 700)          # Saeule
GANTRY_X0, GANTRY_X1 = 96, 566      # Trage: linker/rechter Anschlag
GANTRY_H = 30
BED_X0, BED_X1 = 104, 462           # Druckbett
BED_Y = 606
BED_TH = 15

# ---- Farben, bewusst im flachen Look des Videos ----
BODY = (214, 214, 214)
BODY_D = (188, 188, 188)
EDGE = (150, 150, 150)
DARK = (45, 45, 45)
BED_C = (52, 52, 52)
NOZ = (38, 38, 38)
GREEN = (37, 157, 65)
FILA = (206, 168, 74)
HOT = (214, 92, 74)
AIR = (108, 150, 214)

# Fahrbereich der Duese: z=0 ganz unten am Bett, z=1 oben
Z_LOW, Z_HIGH = BED_Y - 78, 190


def _rr(d, box, r, fill=None, outline=None, w=2):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=w)


def gantry_y(z):
    """Hoehe der Trage fuer z in 0..1."""
    return Z_LOW - (Z_LOW - Z_HIGH) * max(0.0, min(1.0, z))


def nozzle_xy(x, z):
    """Duesenspitze fuer x,z in 0..1."""
    nx = GANTRY_X0 + 40 + (GANTRY_X1 - GANTRY_X0 - 120) * max(0.0, min(1.0, x))
    return nx, gantry_y(z) + 96


def _chassis(d, z):
    """Sockel, Saeule, Display, Bett - alles, was stillsteht."""
    _rr(d, BASE, 26, fill=BODY + (255,))
    _rr(d, (BASE[0] + 14, BASE[1] + 10, BASE[2] - 14, BASE[1] + 26), 8,
        fill=BODY_D + (255,))
    _rr(d, SCREEN, 12, fill=DARK + (255,))
    _rr(d, (SCREEN[0] + 12, SCREEN[1] + 12, SCREEN[2] - 12, SCREEN[1] + 22), 5,
        fill=(120, 120, 120, 255))
    _rr(d, (SCREEN[0] + 12, SCREEN[1] + 30, SCREEN[0] + 74, SCREEN[1] + 40), 5,
        fill=(96, 96, 96, 255))
    d.ellipse([SCREEN[2] - 34, SCREEN[1] + 28, SCREEN[2] - 16, SCREEN[1] + 46],
              fill=GREEN + (255,))

    _rr(d, COL, 18, fill=BODY + (255,))
    _rr(d, (COL[0] + 30, COL[1] + 22, COL[0] + 42, COL[3] - 30), 6,
        fill=BODY_D + (255,))
    for yy in range(COL[1] + 60, COL[3] - 40, 84):          # Schraubenreihe
        d.ellipse([COL[0] + 60, yy, COL[0] + 72, yy + 12], fill=EDGE + (255,))

    # Bett auf zwei Stuetzen
    _rr(d, (BED_X0 + 70, BED_Y + BED_TH, BED_X0 + 110, BED_Y + 74), 8,
        fill=BODY_D + (255,))
    _rr(d, (BED_X1 - 130, BED_Y + BED_TH, BED_X1 - 90, BED_Y + 74), 8,
        fill=BODY_D + (255,))
    _rr(d, (BED_X0, BED_Y, BED_X1, BED_Y + BED_TH), 5, fill=BED_C + (255,))
    d.line([(BED_X0 + 8, BED_Y + 4), (BED_X1 - 8, BED_Y + 4)],
           fill=(84, 84, 84, 255), width=2)


def _toolhead(d, x, z, retract=0.0, hot=False):
    """Trage, Druckkopf, Duese. retract 0..1 zieht das Filament sichtbar zurueck."""
    gy = gantry_y(z)
    _rr(d, (GANTRY_X0, gy, GANTRY_X1, gy + GANTRY_H), 10, fill=BODY_D + (255,))
    d.line([(GANTRY_X0 + 12, gy + GANTRY_H / 2), (GANTRY_X1 - 12, gy + GANTRY_H / 2)],
           fill=EDGE + (255,), width=3)

    nx = GANTRY_X0 + 40 + (GANTRY_X1 - GANTRY_X0 - 120) * max(0.0, min(1.0, x))
    hw, hh = 46, 78
    _rr(d, (nx - hw, gy - 16, nx + hw, gy - 16 + hh), 12, fill=BODY + (255,))
    _rr(d, (nx - hw, gy - 16, nx + hw, gy - 16 + hh), 12, outline=EDGE + (255,), w=2)

    # Filamentweg im Kopf, zieht sich beim Rueckzug nach oben
    fy0 = gy - 6
    fy1 = gy + 44 - 30 * retract
    d.line([(nx, fy0), (nx, fy1)], fill=FILA + (255,), width=7)

    # Luefter als Kreis mit Speichen
    d.ellipse([nx - 30, gy + 2, nx + 2, gy + 34], outline=EDGE + (255,), width=3)
    for k in range(4):
        a = math.radians(k * 90 + 20)
        d.line([(nx - 14 + math.cos(a) * 4, gy + 18 + math.sin(a) * 4),
                (nx - 14 + math.cos(a) * 13, gy + 18 + math.sin(a) * 13)],
               fill=EDGE + (255,), width=3)

    # Duese
    ny = gy - 16 + hh
    d.polygon([(nx - 17, ny), (nx + 17, ny), (nx + 6, ny + 18), (nx - 6, ny + 18)],
              fill=NOZ + (255,))
    if hot:
        d.ellipse([nx - 7, ny + 14, nx + 7, ny + 28], fill=HOT + (255,))
    return nx, ny + 18


def _tower(d, cx, w, h, top_y=None):
    """Kleines gedrucktes Tuermchen auf dem Bett."""
    y1 = BED_Y
    y0 = y1 - h if top_y is None else top_y
    _rr(d, (cx - w / 2, y0, cx + w / 2, y1), 4, fill=(96, 96, 96, 255))
    yy = y0 + 5
    while yy < y1 - 3:                                   # Schichtlinien
        d.line([(cx - w / 2 + 3, yy), (cx + w / 2 - 3, yy)],
               fill=(120, 120, 120, 255), width=2)
        yy += 8
    return y0


def _string(d, p0, p1, sag=26, wob=7):
    """Duenner Faden zwischen zwei Punkten, leicht durchhaengend."""
    pts = []
    for i in range(29):
        t = i / 28
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t + math.sin(math.pi * t) * sag
        y += math.sin(t * 11) * wob * math.sin(math.pi * t)
        pts.append((x, y))
    d.line(pts, fill=FILA + (255,), width=5, joint="curve")


def _airflow(d, nx, ny, p=1.0):
    """Luftstrom vom Luefter schraeg nach unten links."""
    for k in range(3):
        off = k * 23
        x0, y0 = nx - 32, ny - 12 + off
        ln = 78 * p
        d.line([(x0, y0), (x0 - ln, y0 + ln * 0.42)], fill=AIR + (255,), width=5)
        if p > 0.55:
            ax, ay = x0 - ln, y0 + ln * 0.42
            d.polygon([(ax, ay), (ax + 15, ay - 4), (ax + 8, ay - 15)],
                      fill=AIR + (255,))


def _overhang(d, cx, droop=0.0):
    """Bauteil mit 45-Grad-Ueberhang. droop 0 = sauber, 1 = haengt durch."""
    y1 = BED_Y
    _rr(d, (cx - 32, y1 - 120, cx + 32, y1), 4, fill=(96, 96, 96, 255))
    steps = 8
    pts_top, pts_bot = [], []
    for i in range(steps + 1):
        t = i / steps
        x = cx + 32 + 110 * t
        y = y1 - 120 + 5 * t + 52 * droop * (t ** 2)
        pts_top.append((x, y))
        pts_bot.append((x, y + 24 + 14 * droop * (t ** 2)))
    d.polygon(pts_top + pts_bot[::-1], fill=(96, 96, 96, 255))
    d.line(pts_bot, fill=(126, 126, 126, 255) if droop < 0.2 else HOT + (255,),
           width=4, joint="curve")


def _flachteil(d, cx, w, h, lift=0.0, brim=0.0):
    """Flaches Teil auf dem Bett. lift hebt die Ecken (Warping),
       brim legt eine flache Fahne rundherum, die sie unten haelt."""
    y1 = BED_Y
    x0, x1 = cx - w / 2, cx + w / 2

    if brim > 0.02:                                   # Umrandung zuerst, liegt unten
        bw = 88 * brim
        for sx in (x0, x1):
            a, b = (sx - bw, sx + 6) if sx == x0 else (sx - 6, sx + bw)
            d.rounded_rectangle([a, y1 - 9, b, y1], 3, fill=(158, 158, 158, 255))
            # feine Linien: die Umrandung ist eine einzige gedruckte Schicht
            n = max(int(bw / 9), 1)
            for i in range(n):
                lx = (sx - bw + i * 9) if sx == x0 else (sx + 6 + i * 9)
                d.line([(lx, y1 - 8), (lx, y1 - 1)], fill=(132, 132, 132, 255),
                       width=2)

    steps = 16
    def kante(t):
        """Nur die aeusseren 45 Prozent heben ab - so verzieht sich ein Teil."""
        u = max(0.0, (abs(2 * t - 1) - 0.55) / 0.45)
        return lift * 46 * u * u

    top, bot = [], []
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        k = kante(t)
        top.append((x, y1 - h - k))
        bot.append((x, y1 - k))
    d.polygon(top + bot[::-1], fill=(96, 96, 96, 255))
    for k in range(1, 4):                              # Schichtlinien
        d.line([(p[0], p[1] + h * k / 4) for p in top],
               fill=(118, 118, 118, 255), width=2, joint="curve")

    if lift > 0.05:                                    # abgehobene Kanten betonen
        n = 5
        d.line(bot[:n], fill=HOT + (255,), width=5, joint="curve")
        d.line(bot[-n:], fill=HOT + (255,), width=5, joint="curve")
    elif brim > 0.5:
        d.line([(x0 - 88 * brim, y1 - 1), (x1 + 88 * brim, y1 - 1)],
               fill=GREEN + (255,), width=5)


def _bubbly_tower(d, cx, w, h, wet=1.0):
    """Turm mit Oberflaechenfehlern durch Feuchtigkeit im Filament.
       wet 0..1 blendet zwischen glatter (0) und blasiger Wand (1).
       Rein deterministisch (sin/cos), damit ein Frame reproduzierbar bleibt."""
    y1 = BED_Y
    y0 = y1 - h
    _rr(d, (cx - w / 2, y0, cx + w / 2, y1), 4, fill=(96, 96, 96, 255))
    yy, row = y0 + 5, 0
    while yy < y1 - 3:
        jit = wet * 2.6 * math.sin(row * 2.3 + 0.7)
        d.line([(cx - w / 2 + 3 + jit, yy), (cx + w / 2 - 3 - jit, yy)],
               fill=(120, 120, 120, 255), width=2)
        yy += 8
        row += 1
    if wet > 0.04:                                      # kleine Blasen, verteilt
        for i in range(16):
            fx = math.sin(i * 12.9017) * 0.5 + 0.5
            fy = math.sin(i * 7.2331 + 1.7) * 0.5 + 0.5
            bx = cx - w / 2 + 7 + fx * (w - 14)
            by = y0 + 8 + fy * (h - 16)
            if by > y1 - 4:
                continue
            r = (1.6 + 2.2 * abs(math.sin(i * 3.11))) * wet
            d.ellipse([bx - r, by - r, bx + r, by + r],
                      fill=(152, 152, 152, 255))
    return y0


def _pop_bursts(d, nx, ny, t, dur):
    """Kurze Dampf-Poppser an der Duesenspitze - unregelmaessig wie im Original."""
    times = (0.14, 0.30, 0.44, 0.60, 0.74, 0.88)
    tt = t / dur
    for tp in times:
        dt = tt - tp
        if 0 <= dt < 0.09:
            ph = dt / 0.09
            r = 8 + 24 * ph
            col = (120, 162, 194, 255)
            d.ellipse([nx - r, ny - r, nx + r, ny + r], outline=col, width=3)
            for a in range(0, 360, 60):
                ang = math.radians(a)
                x0, y0 = nx + math.cos(ang) * r * 0.55, ny + math.sin(ang) * r * 0.55
                x1, y1 = nx + math.cos(ang) * r * 1.25, ny + math.sin(ang) * r * 1.25
                d.line([(x0, y0), (x1, y1)], fill=col, width=2)


# =========================================================
#  Fertige Szenenbilder
# =========================================================
def frame(mode, t, dur, seed=0):
    """Ein Einzelbild der Simulation.

    mode:
      'reisen'    Duese faehrt zwischen zwei Tuermen, zieht einen Faden
      'rueckzug'  dasselbe mit Rueckzug - kein Faden
      'zhop'      Duese hebt beim Reisen ueber das Bauteil ab
      'ueberhang' Ueberhang haengt durch, Luefter aus
      'kuehlung'  Ueberhang bleibt sauber, Luefter blaest
      'warp'      die Ecken des Teils ziehen beim Abkuehlen hoch
      'umrandung' Umrandung waechst an und haelt die Ecken unten
      'feucht'    Duese poppt, Wand bekommt Blasen (feuchtes Filament)
      'trocken'   dieselbe Wand glatt und ruhig (getrocknetes Filament)
    """
    im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    p = max(0.0, min(1.0, t / dur))

    if mode in ("reisen", "rueckzug", "zhop"):
        cx_l, cx_r = BED_X0 + 96, BED_X1 - 96
        _chassis(d, 0)
        ty_l = _tower(d, cx_l, 58, 130)
        ty_r = _tower(d, cx_r, 58, 130)

        # Fahrt: erst warten, dann von links nach rechts, dann warten
        go = max(0.0, min(1.0, (p - 0.22) / 0.52))
        ease = go * go * (3 - 2 * go)
        xr_l = (cx_l - GANTRY_X0 - 40) / (GANTRY_X1 - GANTRY_X0 - 120)
        xr_r = (cx_r - GANTRY_X0 - 40) / (GANTRY_X1 - GANTRY_X0 - 120)
        xr = xr_l + (xr_r - xr_l) * ease

        if mode == "zhop":
            z = 0.46 + 0.24 * math.sin(math.pi * min(max(ease * 1.02, 0), 1))
        else:
            z = 0.46
        retract = 1.0 if (mode == "rueckzug" and 0.02 < go < 0.99) else 0.0
        nx, ny = _toolhead(d, xr, z, retract=retract, hot=True)

        if mode == "reisen" and go > 0.02:
            _string(d, (cx_l, ty_l + 12), (nx, ny - 4),
                    sag=20 + 16 * math.sin(math.pi * min(go, 1)))
        return im

    if mode in ("warp", "umrandung"):
        cx = (BED_X0 + BED_X1) / 2
        _chassis(d, 0)
        if mode == "warp":
            lift = min(1.0, max(0.0, (p - 0.18) / 0.5))
            _flachteil(d, cx, 230, 46, lift=lift, brim=0.0)
        else:
            grow = min(1.0, max(0.0, (p - 0.18) / 0.42))
            _flachteil(d, cx, 230, 46, lift=0.0, brim=grow)
        swing = 0.5 + 0.5 * math.sin(p * math.pi * 1.6)
        _toolhead(d, 0.30 + 0.40 * swing, 0.40, hot=True)
        return im

    if mode in ("feucht", "trocken"):
        cx = (BED_X0 + BED_X1) / 2
        _chassis(d, 0)
        grow = min(1.0, max(0.0, (p - 0.06) / 0.80))
        h = 40 + 128 * grow
        wet = 1.0 if mode == "feucht" else 0.0
        _bubbly_tower(d, cx, 76, h, wet=wet)
        z = 0.10 + 0.52 * grow
        nx, ny = _toolhead(d, 0.5, z, hot=True)
        if mode == "feucht":
            _pop_bursts(d, nx, ny + 4, t, dur)
        return im

    # --- Ueberhang mit und ohne Kuehlung ---
    cx = (BED_X0 + BED_X1) / 2 - 40
    _chassis(d, 0)
    if mode == "ueberhang":
        # sackt sichtbar ab, statt schon durchgehaengt dazustehen
        g = min(1.0, max(0.0, (p - 0.14) / 0.46))
        droop = g * g * (3 - 2 * g)
    else:
        droop = 0.0
    _overhang(d, cx, droop)
    swing = 0.5 + 0.5 * math.sin(p * math.pi * 2.0)
    nx, ny = _toolhead(d, 0.62 + 0.06 * swing, 0.34, hot=True)
    if mode == "kuehlung":
        _airflow(d, nx, ny, p=min(1.0, max(0.0, (p - 0.12) / 0.3)))
    return im


def stage(mode, t, dur, scale=1.0, seed=0):
    """Simulationsbild mit weichem Schlagschatten, fertig zum Einsetzen."""
    im = frame(mode, t, dur, seed)
    if abs(scale - 1.0) > 0.01:
        im = im.resize((max(int(CW * scale), 2), max(int(CH * scale), 2)),
                       Image.LANCZOS)
    sh, pad = P.with_shadow(im, off=(0, 18), blur=26, alpha=70)
    return sh
