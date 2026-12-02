#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Komplettes Video im insiderforce-Look.
Aufbau, Timing, Typo, Claude-Mark, Karten, Pills, Callouts 1:1 nachgebaut.
"""
import os, sys, json, math, subprocess
from PIL import Image, ImageDraw, ImageFilter
import kinetic as K
import parts as P
import bambu as B
import printer as PR
import geraete as G
import sync as SY

W, H, FPS = K.W, K.H, K.FPS
INK, BG, ACCENT = K.INK, K.BG, K.ACCENT
F = K.F

# ---------- y-Raster (aus der Referenz gemessen, in % der Höhe) ----------
Y_MARK_T = 0.304
Y_T1, Y_T2, Y_BAR = 0.461, 0.537, 0.610
Y_NUM, Y_NAME = 0.425, 0.525
Y_KOPF, Y_HERO = 0.162, 0.212
Y_PILL, Y_CARD = 0.362, 0.510
Y_FAZ, Y_FAZ2 = 0.704, 0.766

S_KLEIN, S_HERO = 66, 150
S_NUM, S_NAME = 235, 175
S_T1, S_T2 = 171, 112
S_BAR = 62
S_CARD = 32
S_PILL = 52
S_BULLET = 58


# =========================================================
#  Element-Basis
# =========================================================
class El:
    def __init__(self, t0=0.0):
        self.t0 = t0
    def draw(self, img, t):
        pass


class Sprite(El):
    """Bild-Element mit Eintritts-Animation (Skalierung + Versatz)."""
    def __init__(self, sprite, cx, cy, t0=0.0, dur=0.55,
                 from_scale=0.55, from_off=(0, 210), ease="cubic"):
        super().__init__(t0)
        self.s = sprite
        self.cx, self.cy = cx, cy
        self.dur = dur
        self.fs = from_scale
        self.fo = from_off
        self.ease = ease
    def draw(self, img, t):
        if t < self.t0:
            return
        p = min((t - self.t0) / self.dur, 1.0)
        p = K.ease_out_back(p, 0.85) if self.ease == "back" else K.ease_out_cubic(p)
        sc = self.fs + (1 - self.fs) * p
        x = self.cx + self.fo[0] * (1 - p)
        y = self.cy + self.fo[1] * (1 - p)
        s = self.s
        if abs(sc - 1) > 0.005:
            s = s.resize((max(int(s.width * sc), 2), max(int(s.height * sc), 2)),
                         Image.LANCZOS)
        if p < 0.35:
            a = p / 0.35
            s = s.copy()
            s.putalpha(s.getchannel("A").point(lambda v: int(v * a)))
        img.paste(s, (int(x - s.width / 2), int(y - s.height / 2)), s)


class MarkEl(El):
    """Claude-Zeichen, fährt aus der Ecke ins Bild."""
    def __init__(self, sprite, cx, cy, from_cx, from_cy, t0=0.0, dur=0.60):
        super().__init__(t0)
        self.s = sprite
        self.to = (cx, cy)
        self.fr = (from_cx, from_cy)
        self.dur = dur
    def draw(self, img, t):
        p = K.ease_out_cubic(min(max((t - self.t0) / self.dur, 0), 1))
        x = self.fr[0] + (self.to[0] - self.fr[0]) * p
        y = self.fr[1] + (self.to[1] - self.fr[1]) * p
        img.paste(self.s, (int(x - self.s.width / 2), int(y - self.s.height / 2)),
                  self.s)


class RotEl(El):
    """Sprite, das beim Einfahren rotiert und danach langsam weiterdreht."""
    def __init__(self, sprite, cx, cy, from_cx=None, from_cy=None, t0=0.0,
                 dur=0.60, spin=14.0, rot0=0.0):
        super().__init__(t0)
        self.s = sprite
        self.to = (cx, cy)
        self.fr = (cx if from_cx is None else from_cx,
                   cy if from_cy is None else from_cy)
        self.dur = dur
        self.spin = spin
        self.rot0 = rot0
    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        x = self.fr[0] + (self.to[0] - self.fr[0]) * p
        y = self.fr[1] + (self.to[1] - self.fr[1]) * p
        ang = self.rot0 + self.spin * (t - self.t0)
        s = self.s.rotate(ang, resample=Image.BILINEAR, expand=False)
        img.paste(s, (int(x - s.width / 2), int(y - s.height / 2)), s)


class ArrowEl(El):
    """Gebogener Pfeil, der sich auf ein Ziel zuzeichnet.
       Fuer 'schau genau auf diese Zeile'."""
    def __init__(self, p_from, p_to, t0=0.0, dur=0.55, bow=0.28,
                 width=9, color=(26, 26, 26), head=40):
        super().__init__(t0)
        self.a, self.b = p_from, p_to
        self.dur = dur
        self.bow = bow
        self.w = width
        self.c = color
        self.head = head

    def _pt(self, t):
        ax, ay = self.a
        bx, by = self.b
        mx, my = (ax + bx) / 2, (ay + by) / 2
        dx, dy = bx - ax, by - ay
        cx, cy = mx - dy * self.bow, my + dx * self.bow      # Kontrollpunkt
        u = 1 - t
        return (u * u * ax + 2 * u * t * cx + t * t * bx,
                u * u * ay + 2 * u * t * cy + t * t * by)

    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        pts = [self._pt(i / 40 * p) for i in range(41)]
        d.line(pts, fill=self.c + (255,), width=self.w, joint="curve")
        if p > 0.55:
            tip = self._pt(p)
            prev = self._pt(max(p - 0.05, 0.0))
            ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
            hp = min((p - 0.55) / 0.3, 1.0) * self.head
            d.polygon([tip,
                       (tip[0] - hp * math.cos(ang - 0.42),
                        tip[1] - hp * math.sin(ang - 0.42)),
                       (tip[0] - hp * math.cos(ang + 0.42),
                        tip[1] - hp * math.sin(ang + 0.42))],
                      fill=self.c + (255,))
        img.paste(lay, (0, 0), lay)


class PrinterEl(El):
    """Animierte A1-mini-Simulation: zeigt, was die Einstellung bewirkt."""
    def __init__(self, mode, cx, cy, t0=0.0, dur=0.7, scale=1.0, span=5.0):
        super().__init__(t0)
        self.mode = mode
        self.cx, self.cy = cx, cy
        self.dur = dur
        self.scale = scale
        self.span = span

    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        s = PR.stage(self.mode, t - self.t0, self.span, scale=self.scale)
        sc = 0.72 + 0.28 * p
        y = self.cy - 60 * (1 - p)
        if abs(sc - 1) > 0.005:
            s = s.resize((max(int(s.width * sc), 2), max(int(s.height * sc), 2)),
                         Image.LANCZOS)
        if p < 0.35:
            s = s.copy()
            s.putalpha(s.getchannel("A").point(lambda v: int(v * p / 0.35)))
        img.paste(s, (int(self.cx - s.width / 2), int(y - s.height / 2)), s)


class MoveEl(El):
    """Sprite, das hereinkommt und spaeter an eine zweite Position mit
       anderer Groesse umzieht. So darf ein Geraet erst gross wirken und
       macht danach Platz fuer die Massangabe darunter."""
    def __init__(self, sprite, cx, cy, t0=0.0, dur=0.68, from_scale=0.60,
                 from_off=(0, 190), ziel=None, t_um=None, dur_um=0.80):
        super().__init__(t0)
        self.s = sprite
        self.cx, self.cy = cx, cy
        self.dur = dur
        self.fs, self.fo = from_scale, from_off
        self.ziel = ziel                 # (cx, cy, scale)
        self.t_um, self.du = t_um, dur_um

    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        sc = self.fs + (1 - self.fs) * p
        x = self.cx + self.fo[0] * (1 - p)
        y = self.cy + self.fo[1] * (1 - p)
        if self.ziel and self.t_um is not None and t > self.t_um:
            q = K.ease_out_cubic(min((t - self.t_um) / self.du, 1.0))
            zx, zy, zs = self.ziel
            x += (zx - self.cx) * q
            y += (zy - self.cy) * q
            sc *= 1 + (zs - 1) * q
        s = self.s
        if abs(sc - 1) > 0.005:
            s = s.resize((max(int(s.width * sc), 2), max(int(s.height * sc), 2)),
                         Image.LANCZOS)
        if p < 0.35:
            s = s.copy()
            s.putalpha(s.getchannel("A").point(lambda v: int(v * p / 0.35)))
        img.paste(s, (int(x - s.width / 2), int(y - s.height / 2)), s)


class SchwenkEl(El):
    """Kamerafahrt ueber zwei nebeneinanderstehende Geraete: erst steht A
       im Bild, dann faehrt das Bild nach rechts zu B. Zwei Karten
       hintereinander wuerden den Vergleich zerschneiden."""
    def __init__(self, a, b, cy, abstand, t0=0.0, dur=0.68,
                 t_fahrt=3.2, dur_fahrt=1.20, ziel=None, t_um=None,
                 dur_um=0.80):
        super().__init__(t0)
        self.a, self.b = a, b
        self.cy = cy
        self.ab = abstand
        self.dur = dur
        self.tf, self.df = t_fahrt, dur_fahrt
        self.ziel = ziel                 # (cy, scale) nach der Fahrt
        self.t_um, self.du = t_um, dur_um

    def draw(self, img, t):
        if t < self.t0:
            return
        e = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        # Smoothstep statt ease-out: die Fahrt soll anfahren und abbremsen.
        # Mit ease-out steht das zweite Geraet schon nach einem Drittel.
        q = min(max((t - self.tf) / self.df, 0.0), 1.0)
        cam = self.ab * (q * q * (3 - 2 * q))
        sc, cy = 1.0, self.cy
        if self.ziel and self.t_um is not None and t > self.t_um:
            q = K.ease_out_cubic(min((t - self.t_um) / self.du, 1.0))
            cy += (self.ziel[0] - self.cy) * q
            sc = 1 + (self.ziel[1] - 1) * q
        sc *= 0.68 + 0.32 * e
        y = cy + 190 * (1 - e)
        for sp, ox in ((self.a, 0.0), (self.b, self.ab)):
            x = W / 2 + (ox - cam) * sc
            if x + sp.width < 0 or x - sp.width > W:
                continue
            s = sp
            if abs(sc - 1) > 0.005:
                s = sp.resize((max(int(sp.width * sc), 2),
                               max(int(sp.height * sc), 2)), Image.LANCZOS)
            if e < 0.35:
                s = s.copy()
                s.putalpha(s.getchannel("A").point(lambda v: int(v * e / 0.35)))
            img.paste(s, (int(x - s.width / 2), int(y - s.height / 2)), s)


class GlowEl(El):
    """Leuchtrahmen, die nacheinander kurz aufblitzen. Markiert die
       Rollenplaetze, ohne das Geraet zu verdecken.

       Ein Eintrag ist entweder (cx, cy, radius) fuer einen Kreis oder
       (cx, cy, breite, hoehe, radius) fuer eine Kapsel - die Slots sind
       in der Frontansicht hochkant, ein Kreis passt da nicht drum."""
    def __init__(self, ringe, t0=0.0, step=0.17, halten=1.5,
                 farbe=(37, 157, 65)):
        super().__init__(t0)
        self.r = ringe
        self.step = step
        self.halten = halten
        self.c = farbe

    def draw(self, img, t):
        aktiv = []
        for i, form in enumerate(self.r):
            tt = t - self.t0 - i * self.step
            if 0 < tt < self.halten:
                a = min(tt / 0.22, 1.0) * min((self.halten - tt) / 0.36, 1.0)
                aktiv.append((form, max(0.0, min(1.0, a))))
        if not aktiv:
            return
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for form, a in aktiv:
            col = self.c + (int(215 * a),)
            luft = 1.03 + 0.06 * (1 - a)
            if len(form) == 3:
                cx, cy, rr = form
                r2 = rr * luft
                d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2],
                          outline=col, width=11)
            else:
                cx, cy, bw, bh, rad = form
                bw, bh = bw * luft, bh * luft
                d.rounded_rectangle([cx - bw / 2, cy - bh / 2,
                                     cx + bw / 2, cy + bh / 2],
                                    radius=rad, outline=col, width=11)
        glow = lay.filter(ImageFilter.GaussianBlur(17))
        img.paste(glow, (0, 0), glow)
        img.paste(lay, (0, 0), lay)


class KameraEl(El):
    """Livebild der eingebauten Kamera - laeuft weiter, solange die
       Szene laeuft."""
    def __init__(self, cx, cy, breite, t0=0.0, dur=0.70, span=5.0):
        super().__init__(t0)
        self.cx, self.cy = cx, cy
        self.b = breite
        self.dur = dur
        self.span = span

    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        bild = G.kamera_pov(self.b, t - self.t0, self.span)
        s, _ = P.with_shadow(bild, off=(0, 22), blur=30, alpha=82)
        sc = 0.80 + 0.20 * p
        y = self.cy - 70 * (1 - p)
        if abs(sc - 1) > 0.005:
            s = s.resize((max(int(s.width * sc), 2), max(int(s.height * sc), 2)),
                         Image.LANCZOS)
        if p < 0.35:
            s = s.copy()
            s.putalpha(s.getchannel("A").point(lambda v: int(v * p / 0.35)))
        img.paste(s, (int(self.cx - s.width / 2), int(y - s.height / 2)), s)


class PathEl(El):
    """Navigationspfad als Pillenkette untereinander, Chevrons dazwischen.
       Im Hochformat passt der Pfad nur gestapelt ins Bild."""
    def __init__(self, steps, y0, t0=0.0, step=0.42, size=46, gap=34):
        super().__init__(t0)
        self.y0 = y0
        self.st = step
        self.gap = gap
        self.sprites = [pill_sprite(x, size=size) for x in steps]

    def draw(self, img, t):
        d = ImageDraw.Draw(img)
        y = self.y0
        for i, sp in enumerate(self.sprites):
            tt = t - self.t0 - i * self.st
            if tt > 0:
                p = K.ease_out_back(min(tt / 0.32, 1.0), 0.9)
                s = sp
                if p < 0.995:
                    sc = 0.6 + 0.4 * p
                    s = sp.resize((max(int(sp.width * sc), 2),
                                   max(int(sp.height * sc), 2)), Image.LANCZOS)
                img.paste(s, (int((W - s.width) / 2), int(y - s.height / 2)), s)
            if i < len(self.sprites) - 1:
                cy = y + sp.height / 2 + self.gap / 2
                tc = t - self.t0 - i * self.st - self.st * 0.55
                if tc > 0:
                    for k in (0, 1):
                        oy = cy - 9 + k * 13
                        d.line([(W / 2 - 13, oy - 6), (W / 2, oy + 6)],
                               fill=(125, 125, 125), width=6)
                        d.line([(W / 2, oy + 6), (W / 2 + 13, oy - 6)],
                               fill=(125, 125, 125), width=6)
            y += sp.height + self.gap


class KlickEl(El):
    """Menuepfad zum Mitverfolgen: echte Oberflaechen-Ausschnitte, die der
       Reihe nach eingeblendet und von einem Mauszeiger angetippt werden.
       Erst nach dem Tippen springt der Ausschnitt in den gewaehlten Zustand."""
    def __init__(self, panels, t0=0.45, step=1.35, cur_size=76):
        super().__init__(t0)
        self.p = panels          # [(bild0, bild1, tap_xy, (cx, cy)), ...]
        self.step = step
        self.cur = B.zeiger(cur_size)

    def _zeiten(self, i):
        t_in = self.t0 + i * self.step
        return t_in, t_in + self.step * 0.56

    def draw(self, img, t):
        ziel_vorher = None
        zeiger_pos = None
        for i, (a, b, tap, (cx, cy)) in enumerate(self.p):
            t_in, t_tap = self._zeiten(i)
            if t < t_in:
                continue
            sp = b if t >= t_tap else a
            e = K.ease_out_cubic(min((t - t_in) / 0.42, 1.0))
            sc = 0.80 + 0.20 * e
            im = sp
            if sc < 0.995:
                im = sp.resize((max(int(sp.width * sc), 2),
                                max(int(sp.height * sc), 2)), Image.LANCZOS)
            if e < 0.5:
                im = im.copy()
                im.putalpha(im.getchannel("A").point(lambda v: int(v * e / 0.5)))
            img.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)

            # Zielpunkt des Zeigers in Bildkoordinaten
            zx = cx - sp.width / 2 + tap[0]
            zy = cy - sp.height / 2 + tap[1]
            if t >= t_tap - 0.42:
                zeiger_pos = (zx, zy, t_tap)
            elif ziel_vorher is None:
                ziel_vorher = (zx, zy)

        if zeiger_pos is None:
            return
        zx, zy, t_tap = zeiger_pos
        # kurz vor dem Tippen faehrt der Zeiger heran, beim Tippen zuckt er
        anfahrt = K.ease_out_cubic(min(max((t - (t_tap - 0.42)) / 0.42, 0.0), 1.0))
        if ziel_vorher:
            zx = ziel_vorher[0] + (zx - ziel_vorher[0]) * anfahrt
            zy = ziel_vorher[1] + (zy - ziel_vorher[1]) * anfahrt
        klick = max(0.0, 1.0 - abs(t - t_tap) / 0.16)
        c = self.cur
        sc = 1.0 - 0.16 * klick
        if sc < 0.995:
            c = c.resize((max(int(c.width * sc), 2), max(int(c.height * sc), 2)),
                         Image.LANCZOS)
        img.paste(c, (int(zx - c.width * 0.16), int(zy - c.height * 0.10)), c)


class PhoneEl(El):
    """Handy-Mockup: faehrt herein und scrollt danach langsam."""
    def __init__(self, phone, cx, cy, t0=0.0, dur=0.8, scroll_speed=0.115):
        super().__init__(t0)
        self.ph = phone
        self.cx, self.cy = cx, cy
        self.dur = dur
        self.sp = scroll_speed
    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        scroll = min(max((t - self.t0 - self.dur) * self.sp, 0.0), 1.0)
        s = self.ph.frame(scroll)
        sc = 0.5 + 0.5 * p
        y = self.cy - 150 * (1 - p)
        if abs(sc - 1) > 0.005:
            s = s.resize((max(int(s.width * sc), 2), max(int(s.height * sc), 2)),
                         Image.LANCZOS)
        if p < 0.35:
            a = p / 0.35
            s = s.copy()
            s.putalpha(s.getchannel("A").point(lambda v: int(v * a)))
        img.paste(s, (int(self.cx - s.width / 2), int(y - s.height / 2)), s)


class Callout(El):
    """Gestrichelte Linie + Kreis von der Karte zur Pill."""
    def __init__(self, p_from, p_to, t0=0.0, dur=0.40, circ_r=26):
        super().__init__(t0)
        self.a, self.b = p_from, p_to
        self.dur = dur
        self.r = circ_r
    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        ax, ay = self.a
        bx, by = self.b
        mx, my = ax + (bx - ax) * 0.42, ay + (by - ay) * 0.42
        ex, ey = ax + (bx - ax) * p, ay + (by - ay) * p
        P.dashed_line(d, (ax, ay), (ex, ey), 12, 10, 3, (95, 95, 95, 255))
        if p > 0.45:
            P.dashed_circle(d, mx, my, self.r * min((p - 0.45) / 0.3, 1.0),
                            13, 11, 3, (95, 95, 95, 255))
        img.paste(lay, (0, 0), lay)


class Bar(El):
    """Schwarzer Balken mit weisser Schrift, wischt von links auf."""
    def __init__(self, text, y, size=S_BAR, t0=0.0, dur=0.50, pad=(28, 16)):
        super().__init__(t0)
        self.text = text
        self.y = y
        self.f = F("semi", size)
        self.dur = dur
        self.pad = pad
        d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        tw = d.textlength(text, font=self.f)
        self.w = int(tw + pad[0] * 2)
        self.h = int(size * 1.34 + pad[1] * 2)
        self.lay = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        dd = ImageDraw.Draw(self.lay)
        dd.rounded_rectangle([0, 0, self.w - 1, self.h - 1], radius=10,
                             fill=(20, 20, 20, 255))
        dd.text((pad[0], (self.h - size * 1.22) / 2), text, font=self.f,
                fill=(248, 248, 248, 255))
    def draw(self, img, t):
        if t < self.t0:
            return
        p = K.ease_out_cubic(min((t - self.t0) / self.dur, 1.0))
        cw = max(int(self.w * p), 1)
        img.paste(self.lay.crop((0, 0, cw, self.h)),
                  (int((W - self.w) / 2), int(self.y - self.h / 2)),
                  self.lay.crop((0, 0, cw, self.h)))


class Bullets(El):
    """Sparkle-Aufzählung, Zeile für Zeile."""
    def __init__(self, items, y0, t0=0.0, step=0.45, size=S_BULLET, x=210):
        super().__init__(t0)
        self.items = items
        self.y0 = y0
        self.step = step
        self.f = F("medium", size)
        self.size = size
        self.x = x
    def draw(self, img, t):
        d = ImageDraw.Draw(img)
        for i, it in enumerate(self.items):
            tt = t - self.t0 - i * self.step
            if tt <= 0:
                continue
            p = K.ease_out_cubic(min(tt / 0.28, 1.0))
            y = self.y0 + i * int(self.size * 1.62)
            col = tuple(int(200 + (INK[j] - 200) * p) for j in range(3))
            P.sparkle_path(d, self.x, y + self.size * 0.44,
                           self.size * 0.42 * (0.4 + 0.6 * p), col)
            d.text((self.x + self.size * 0.85, y), it, font=self.f, fill=col)


# =========================================================
#  Szene
# =========================================================
class Scene:
    def __init__(self, dur, out="scale", inn="none"):
        self.dur = dur
        self.els = []
        self.out = out
        self.inn = inn
    def add(self, e):
        self.els.append(e)
        return e
    def render(self, t):
        img = K.background()
        for e in self.els:
            e.draw(img, t)
        # Ausgang
        if self.out == "scale":
            w = 0.24
            if t > self.dur - w:
                p = (t - (self.dur - w)) / w
                sc = 1 + 0.20 * K.ease_out_cubic(p)
                nw, nh = int(W * sc), int(H * sc)
                img = img.resize((nw, nh), Image.LANCZOS).crop(
                    ((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))
                img = Image.blend(img, Image.new("RGB", (W, H), BG), min(p * 0.95, 1))
        elif self.out == "blur":
            w = 0.13
            if t > self.dur - w:
                p = (t - (self.dur - w)) / w
                sc = 1 + 0.07 * p
                nw, nh = int(W * sc), int(H * sc)
                img = img.resize((nw, nh), Image.LANCZOS).crop(
                    ((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))
                img = img.filter(ImageFilter.GaussianBlur(2 + 26 * p))
        if self.inn == "blur" and t < 0.10:
            p = 1 - t / 0.10
            img = img.filter(ImageFilter.GaussianBlur(1 + 16 * p))
        return img


# =========================================================
#  Bausteine
# =========================================================
DEKO = "zahnrad"      # per JSON-Feld "deko": zahnrad | spule | zacken

_gear_cache = {}
def gear(size, color=(30, 30, 30), teeth=12, grad=True, shadow=True, blur=0.0):
    """Deko-Form der Reihe. Welche es ist, entscheidet DEKO - so bekommt
       jedes Video ein eigenes Motiv, ohne dass die Szenen sich aendern."""
    k = (DEKO, size, color, teeth, grad, shadow, blur)
    if k in _gear_cache:
        return _gear_cache[k]
    if DEKO == "spule":
        # Wicklung leicht abgesetzt vom Flansch, sonst verschwindet die Textur
        d = 24 if sum(color) < 380 else -24
        fila = tuple(max(0, min(255, c + d)) for c in color)
        sp = B.spool_sprite(size, fila=fila, body=color, shadow=shadow, blur=blur)
    elif DEKO == "zacken":
        sp = B.star_sprite(size, color, 20, grad, shadow, blur)
    else:
        sp = B.gear_sprite(size, color, teeth, grad, shadow, blur)
    _gear_cache[k] = sp
    return sp


def corner_marks(sc, t0=0.0):
    """Zwei grosse Zahnräder fahren diagonal aus gegenüberliegenden Ecken
       und drehen sich dabei gegenläufig weiter."""
    a = gear(1500, (30, 30, 30), 14, shadow=False)
    b = gear(1340, (30, 30, 30), 12, shadow=False)
    sc.add(RotEl(a, 1050, 110, 1600, -420, t0=t0, dur=0.62, spin=-13.0))
    sc.add(RotEl(b, 60, 1810, -520, 2320, t0=t0 + 0.04, dur=0.66, spin=16.0,
                 rot0=11.0))


def txt(text, y, weight, size, t0, mode="letter", span=0.22, dur=0.20,
        seed=1, order="random", color=INK, upper=False):
    return K.TextElement(
        K.Line([K.Run(text, weight, size, color=color, upper=upper)], int(H * y)),
        t0=t0, mode=mode, span=span, dur=dur, order=order, seed=seed)


def settings_card(rows, title="Einstellungen", width=0.84, angle=-2.0,
                  highlight=None, dropdown=None, chevrons=(), dim=()):
    """Dunkle Karte im Bambu-Studio-Layout: Label links, Wertfeld rechts.
       Rueckgabe: (Sprite, Anker). Anker sind die linken Mitten der
       Wertfelder in Sprite-Koordinaten - Ziele fuer einen Pfeil.
       Bei gedrehter Karte gibt es keine Anker (None)."""
    card, anchors = B.studio_card(int(W * width), rows, title,
                                  F("regular", S_CARD), F("medium", 24),
                                  F("semi", 38), F("regular", 26),
                                  highlight=highlight, dropdown=dropdown,
                                  chevrons=chevrons, dim=dim)
    if abs(angle) > 0.01:
        card = card.rotate(angle, resample=Image.BICUBIC, expand=True)
        anchors = None
    sh, pad = P.with_shadow(card, off=(6, 20), blur=26, alpha=105)
    if anchors is not None:
        anchors = [(x + pad, y + pad) for x, y in anchors]
    return sh, anchors


def pill_sprite(text, icon=None, size=S_PILL):
    im = P.pill(text, F("semi", size), icon)
    sh, _ = P.with_shadow(im, off=(4, 12), blur=16, alpha=95)
    return sh


# =========================================================
#  Szenen des Videos
# =========================================================
def sc_hook(kopf, hero, bar_text="", dur=3.7, sim=None, geraet=None):
    """kopf: erste Titelzeile (z.B. '5 EINSTELLUNGEN')
       hero: zweite Titelzeile, meist fett (z.B. 'die keiner ändert')
       bar_text: Text im schwarzen Balken darunter, leer = kein Balken
       geraet: statt der Wortmarke ein Geraet als Aufmacher"""
    s = Scene(dur, out="blur")
    if geraet:
        # Ein Drucker im ersten Frame sagt sofort, worum es geht - die
        # Wortmarke allein muss man erst lesen.
        s.add(RotEl(gear(560, (213, 213, 213), 14, grad=False, shadow=False,
                         blur=15), 30, 120, t0=0.0, dur=0.9, spin=9.0))
        s.add(RotEl(gear(700, (220, 220, 220), 12, grad=False, shadow=False,
                         blur=19), 900, 1760, t0=0.0, dur=1.1, spin=-7.0,
                    rot0=12.0))
        s.add(txt(kopf, 0.152, "black", 140, 0.02, span=0.18, dur=0.18,
                  seed=11, upper=True))
        s.add(txt(hero, 0.226, "bold", 100, 0.30, span=0.20, dur=0.18,
                  seed=12))
        s.add(MoveEl(geraet_sprite(geraet), W // 2, int(H * 0.560), t0=0.16,
                     dur=0.72, from_scale=0.55, from_off=(0, 200)))
        if bar_text:
            s.add(Bar(bar_text, int(H * 0.848), S_BAR, t0=1.20))
        return s
    if sim:
        # Variante mit Simulation: das Problem laeuft ab Sekunde null im Bild.
        # Eine ruhige Titelkarte verliert die ersten Zuschauer sofort.
        s.add(RotEl(gear(560, (216, 216, 216), 14, grad=False, shadow=False,
                         blur=15), 30, 130, t0=0.0, dur=0.8, spin=9.0))
        s.add(RotEl(gear(700, (222, 222, 222), 12, grad=False, shadow=False,
                         blur=19), 910, 1780, t0=0.0, dur=1.0, spin=-7.0,
                    rot0=12.0))
        s.add(txt(kopf, 0.148, "black", 132, 0.02, span=0.17, dur=0.17,
                  seed=11, upper=True))
        s.add(txt(hero, 0.222, "bold", 104, 0.28, span=0.19, dur=0.18, seed=12))
        s.add(PrinterEl(sim, W // 2, int(H * 0.468), t0=0.10, dur=0.55,
                        scale=1.12, span=dur - 0.10))
        if bar_text:
            s.add(Bar(bar_text, int(H * 0.800), S_BAR, t0=1.02))
        s.add(Sprite(B.wordmark(int(W * 0.30)), W // 2, int(H * 0.902),
                     t0=1.55, dur=0.45, from_scale=0.72, from_off=(0, 22)))
        return s

    # unscharfe, langsam drehende Zahnräder als Tiefenschärfe-Deko
    s.add(RotEl(gear(560, (213, 213, 213), 14, grad=False, shadow=False, blur=15),
                30, 120, t0=0.0, dur=0.9, spin=9.0))
    s.add(RotEl(gear(700, (220, 220, 220), 12, grad=False, shadow=False, blur=19),
                900, 1760, t0=0.0, dur=1.1, spin=-7.0, rot0=12.0))
    # Bambu-Lab-Wortmarke: Signature-Element, bleibt unrotiert
    s.add(Sprite(B.wordmark(int(W * 0.50)), W // 2, int(H * Y_MARK_T),
                 t0=0.02, dur=0.5, from_scale=0.55, from_off=(0, 60),
                 ease="back"))
    s.add(txt(kopf, Y_T1, "black", S_T1, 0.30, span=0.24, seed=11, upper=True))
    s.add(txt(hero, Y_T2, "bold", S_T2, 0.72, span=0.26, seed=12))
    if bar_text:
        s.add(Bar(bar_text, int(H * Y_BAR), S_BAR, t0=1.20))
    return s


def sc_sektion(n, name, seed=0, dur=2.25):
    s = Scene(dur, out="blur")
    corner_marks(s, 0.0)
    s.add(txt(f"#{n}", Y_NUM, "black", S_NUM, 0.16, span=0.16, dur=0.22, seed=20 + seed))
    s.add(K.TextElement(
        K.Line([K.Run("/", "medium", S_NAME, color=(95, 95, 95)),
                K.Run(name, "black", S_NAME)], int(H * Y_NAME), gap=0),
        t0=0.42, mode="letter", span=0.26, dur=0.20, seed=30 + seed))
    return s


def sc_block(kopf, hero, rows, pillname, faz, faz2, seed=0,
             pills=None, bullets=None, phone=False, dur=5.3,
             card_titel="Einstellungen", bullet_t0=1.10, bullet_step=0.45):
    s = Scene(dur, out="scale", inn="blur")
    s.add(txt(kopf, Y_KOPF, "medium", S_KLEIN, 0.04, mode="word",
              span=0.46, dur=0.22, order="ltr", seed=40 + seed))
    s.add(txt(hero, Y_HERO, "black", S_HERO, 0.56, span=0.22, seed=50 + seed,
              upper=True))
    if rows:
        card, _ = settings_card(rows, card_titel)
        s.add(Sprite(card, W // 2, int(H * Y_CARD), t0=0.10, dur=0.75,
                     from_scale=0.45, from_off=(0, -170)))
        pw = pill_sprite("/" + pillname)
        px, py = int(W * 0.40), int(H * Y_PILL)
        s.add(Callout((int(W * 0.115), int(H * Y_CARD - card.height / 2 + 46)),
                      (px + 10, py + 40), t0=1.02, dur=0.42))
        s.add(Sprite(pw, px, py, t0=1.10, dur=0.36, from_scale=0.6,
                     from_off=(0, 26), ease="back"))
    if pills:
        for i, (txt_, ic) in enumerate(pills):
            sp = pill_sprite(txt_, ic)
            s.add(Sprite(sp, int(W * (0.44 + 0.03 * i)), int(H * (0.30 + 0.09 * i)),
                         t0=0.95 + i * 0.30, dur=0.34, from_scale=0.6,
                         from_off=(-70, 0), ease="back"))
    if phone:
        s.add(PhoneEl(B.StudioMock(390, 660, seed=5), int(W * 0.72),
                      int(H * 0.525), t0=0.10, dur=0.8))
    if bullets:
        s.add(Bullets(bullets, int(H * (0.395 if phone else 0.40)),
                      t0=bullet_t0, step=bullet_step,
                      size=52 if phone else S_BULLET,
                      x=int(W * 0.075) if phone else 210))
    s.add(txt(faz, Y_FAZ, "medium", S_KLEIN, dur - 2.60, mode="word",
              span=0.42, dur=0.22, order="ltr", seed=60 + seed))
    s.add(txt(faz2, Y_FAZ2, "black", S_HERO, dur - 2.00, span=0.24,
              seed=70 + seed, upper=True))
    return s


def sc_pfad(kopf, hero, steps, dur=5.0):
    """'Wo finde ich das?' - Navigationspfad als gestapelte Pillen."""
    s = Scene(dur, out="scale", inn="blur")
    s.add(txt(kopf, Y_KOPF, "medium", S_KLEIN, 0.04, mode="word",
              span=0.44, dur=0.22, order="ltr", seed=140))
    s.add(txt(hero, Y_HERO, "black", S_HERO, 0.52, span=0.22, seed=150,
              upper=True))
    s.add(PathEl(steps, int(H * 0.40), t0=0.95, step=0.46))
    return s


def sc_klickpfad(kopf, hero, schritte, dur=5.4, breite=0.90):
    """Menuepfad als angeklickte Oberflaeche - so kann man ihn nachmachen."""
    s = Scene(dur, out="scale", inn="blur")
    s.add(txt(kopf, Y_KOPF, "medium", S_KLEIN, 0.04, mode="word",
              span=0.44, dur=0.22, order="ltr", seed=240))
    s.add(txt(hero, Y_HERO, "black", S_HERO, 0.52, span=0.22, seed=250,
              upper=True))

    w = int(W * breite)
    fb, ft = F("regular", 38), F("semi", 42)
    gebaut = []
    for sch in schritte:
        typ = sch["typ"]
        if typ == "objekte":
            a, _ = B.ui_objekte(w, fb, ft, 0)
            b, tap = B.ui_objekte(w, fb, ft, 1)
        elif typ == "baum":
            a, _ = B.ui_baum(w, fb, ft, 0)
            b, tap = B.ui_baum(w, fb, ft, 1)
        elif typ == "reiter":
            fr = F("regular", sch.get("size", 34))
            kw = dict(titel=sch.get("titel"), f_titel=F("semi", 36))
            a, _ = B.ui_reiter(w, sch["tabs"], sch["sel"], fr, 0, **kw)
            b, tap = B.ui_reiter(w, sch["tabs"], sch["sel"], fr, 1, **kw)
        elif typ == "filamente":
            a, _ = B.ui_filamente(w, fb, ft, 0)
            b, tap = B.ui_filamente(w, fb, ft, 1)
        elif typ == "menue":
            fm = F("regular", sch.get("size", 36))
            a, _ = B.ui_menue(w, sch["eintraege"], sch["sel"], fm, 0)
            b, tap = B.ui_menue(w, sch["eintraege"], sch["sel"], fm, 1)
        else:
            raise ValueError(f"Unbekannter Klickpfad-Schritt: {typ}")
        sa, pad = P.with_shadow(a, off=(0, 12), blur=20, alpha=90)
        sb, _p = P.with_shadow(b, off=(0, 12), blur=20, alpha=90)
        gebaut.append([sa, sb, (tap[0] + pad, tap[1] + pad), None, a.height])

    gap = 44
    hoehe = sum(g[4] for g in gebaut) + gap * (len(gebaut) - 1)
    y = int(H * 0.535) - hoehe // 2
    for g in gebaut:
        g[3] = (W // 2, y + g[4] // 2)
        y += g[4] + gap

    schritt = (dur - 1.15) / max(len(gebaut), 1)
    s.add(KlickEl([tuple(g[:4]) for g in gebaut], t0=0.55, step=schritt,
                  cur_size=88))
    return s



def sc_setting(kopf, hero, rows, title, highlight, faz, faz2, seed=0,
               dropdown=None, drop_t0=2.1, arrow=True, dur=7.0, chevrons=(),
               dim=()):
    """Eine einzelne Einstellung gross erklaert: Karte gerade, Zielzeile
       gruen umrandet, Pfeil darauf, optional aufklappende Auswahlliste."""
    s = Scene(dur, out="scale", inn="blur")
    s.add(txt(kopf, Y_KOPF, "medium", S_KLEIN, 0.04, mode="word",
              span=0.44, dur=0.22, order="ltr", seed=160 + seed))
    s.add(txt(hero, Y_HERO, "black", S_HERO, 0.52, span=0.22,
              seed=170 + seed, upper=True))

    cy = int(H * 0.475)
    if dropdown is None:
        card, anch = settings_card(rows, title, angle=0.0, highlight=highlight,
                                   chevrons=chevrons, dim=dim)
        s.add(Sprite(card, W // 2, cy, t0=0.10, dur=0.7,
                     from_scale=0.55, from_off=(0, -150)))
    else:
        # Zwei Karten: geschlossen, danach mit offener Liste. Der Wechsel
        # sitzt genau auf drop_t0, so wirkt es wie ein echter Klick.
        card, anch = settings_card(rows, title, angle=0.0, highlight=highlight,
                                   chevrons=chevrons, dim=dim)
        s.add(Sprite(card, W // 2, cy, t0=0.10, dur=0.7,
                     from_scale=0.55, from_off=(0, -150)))
        for k, op in enumerate((0.34, 0.68, 1.0)):
            dd = dict(dropdown)
            dd["open"] = op
            oc, _ = settings_card(rows, title, angle=0.0, highlight=highlight,
                                  dropdown=dd, chevrons=chevrons, dim=dim)
            s.add(Sprite(oc, W // 2, cy, t0=drop_t0 + k * 0.07, dur=0.01,
                         from_scale=1.0, from_off=(0, 0)))

    if arrow and anch:
        ax, ay = anch[highlight]
        tx = W // 2 - card.width // 2 + ax
        ty = cy - card.height // 2 + ay
        s.add(ArrowEl((int(W * 0.10), int(H * 0.655)), (tx - 18, ty),
                      t0=1.15, dur=0.60, bow=0.24))

    s.add(txt(faz, Y_FAZ, "medium", S_KLEIN, dur - 2.45, mode="word",
              span=0.40, dur=0.22, order="ltr", seed=180 + seed))
    s.add(txt(faz2, Y_FAZ2, "black", 128, dur - 1.85, span=0.24,
              seed=190 + seed, upper=True))
    return s


def sc_sim(kopf, hero, mode, faz, faz2, seed=0, dur=6.5, label=None):
    """A1-mini-Simulation: zeigt am Drucker, was die Einstellung bewirkt."""
    s = Scene(dur, out="scale", inn="blur")
    s.add(txt(kopf, Y_KOPF, "medium", S_KLEIN, 0.04, mode="word",
              span=0.44, dur=0.22, order="ltr", seed=200 + seed))
    s.add(txt(hero, Y_HERO, "black", S_HERO, 0.52, span=0.22,
              seed=210 + seed, upper=True))
    # Bei 1.26 reichte der Sockel bis in die Fazit-Zeile.
    s.add(PrinterEl(mode, W // 2, int(H * 0.440), t0=0.20, dur=0.7,
                    scale=1.16, span=dur - 0.2))
    if label:
        s.add(Sprite(pill_sprite(label[0], label[1] if len(label) > 1 else None),
                     int(W * 0.50), int(H * 0.655), t0=1.5, dur=0.34,
                     from_scale=0.6, from_off=(0, 26), ease="back"))
    s.add(txt(faz, Y_FAZ, "medium", S_KLEIN, dur - 2.45, mode="word",
              span=0.40, dur=0.22, order="ltr", seed=220 + seed))
    s.add(txt(faz2, Y_FAZ2, "black", 128, dur - 1.85, span=0.24,
              seed=230 + seed, upper=True))
    return s



# ---------------------------------------------------------
#  Geraete-Szenen  (Starter-Reihe)
# ---------------------------------------------------------
Y_KOPF_G, Y_HERO_G = 0.118, 0.172      # hoeher, wenn unten die Platte liegt


def deko_hg(s, t0=0.0):
    """Zwei unscharfe, langsam drehende Deko-Formen als Tiefenschaerfe.
       Haelt die Geraete-Szenen im Look der Reihe, auch ohne Sektionskarte."""
    s.add(RotEl(gear(560, (219, 219, 219), 14, grad=False, shadow=False,
                     blur=16), 22, 148, t0=t0, dur=0.9, spin=8.0))
    s.add(RotEl(gear(700, (223, 223, 223), 12, grad=False, shadow=False,
                     blur=20), 1058, 1748, t0=t0, dur=1.1, spin=-6.0,
                rot0=12.0))


def geraet_sprite(bild):
    sh, _ = P.with_shadow(bild, off=(0, 26), blur=32, alpha=86)
    return sh


def sc_marke(kopf, hero, faz, faz2, dur=5.6):
    """Markenkarte: Zeichen gross, Wortmarke darunter."""
    s = Scene(dur, out="scale", inn="blur")
    deko_hg(s)
    s.add(txt(kopf, Y_KOPF, "medium", S_KLEIN, 0.04, mode="word", span=0.46,
              dur=0.22, order="ltr", seed=300))
    s.add(txt(hero, Y_HERO, "black", S_HERO, 0.54, span=0.22, seed=301,
              upper=True))
    # Die Wortmarke enthaelt das Zeichen bereits - ein zweites davor
    # ergaebe zwei Logos untereinander.
    s.add(Sprite(B.wordmark(int(W * 0.66)), W // 2, int(H * 0.462), t0=1.00,
                 dur=0.58, from_scale=0.52, from_off=(0, 54), ease="back"))
    s.add(txt(faz, Y_FAZ, "medium", S_KLEIN, dur - 2.60, mode="word",
              span=0.42, dur=0.22, order="ltr", seed=302))
    s.add(txt(faz2, Y_FAZ2, "black", S_HERO, dur - 2.00, span=0.24, seed=303,
              upper=True))
    return s


def sc_geraet(kopf, hero, sprite, raum=None, faz=None, faz2=None,
              dur=6.8, seed=0, t_um=3.2):
    """Ein Geraet gross im Bild. Mit Bauraum-Platte rueckt es danach hoch
       und die Flaeche klappt darunter auf; ohne Platte bleibt es stehen
       und unten laeuft die Fazit-Zeile."""
    s = Scene(dur, out="scale", inn="blur")
    deko_hg(s)
    hat_raum = raum is not None
    ky = Y_KOPF_G if hat_raum else Y_KOPF
    hy = Y_HERO_G if hat_raum else Y_HERO
    s.add(txt(kopf, ky, "medium", S_KLEIN, 0.04, mode="word", span=0.46,
              dur=0.22, order="ltr", seed=310 + seed))
    s.add(txt(hero, hy, "black", S_HERO, 0.52, span=0.22, seed=320 + seed,
              upper=True))
    ziel = (W // 2, int(H * 0.395), 0.76) if hat_raum else None
    s.add(MoveEl(sprite, W // 2, int(H * (0.450 if hat_raum else 0.455)),
                 t0=0.15, dur=0.70, from_scale=0.60, from_off=(0, 190),
                 ziel=ziel, t_um=t_um))
    if hat_raum:
        s.add(Sprite(raum, W // 2, int(H * 0.760), t0=t_um + 0.28, dur=0.60,
                     from_scale=0.62, from_off=(0, 130), ease="back"))
    if faz:
        s.add(txt(faz, Y_FAZ, "medium", S_KLEIN, dur - 2.55, mode="word",
                  span=0.40, dur=0.22, order="ltr", seed=330 + seed))
        s.add(txt(faz2, Y_FAZ2, "black", 128, dur - 1.95, span=0.24,
                  seed=340 + seed, upper=True))
    return s


def sc_schwenk(kopf, hero, a, b, raum=None, dur=9.0, seed=0,
               t_fahrt=3.4, t_um=5.9):
    """Zwei Geraete nebeneinander, das Bild faehrt vom einen zum anderen.
       Zwei getrennte Karten wuerden den Groessenvergleich zerschneiden."""
    s = Scene(dur, out="scale", inn="blur")
    deko_hg(s)
    s.add(txt(kopf, Y_KOPF_G, "medium", S_KLEIN, 0.04, mode="word", span=0.46,
              dur=0.22, order="ltr", seed=350 + seed))
    s.add(txt(hero, Y_HERO_G, "black", S_HERO, 0.52, span=0.22,
              seed=360 + seed, upper=True))
    ziel = (int(H * 0.395), 0.76) if raum is not None else None
    s.add(SchwenkEl(a, b, int(H * 0.450), 1240, t0=0.15, dur=0.70,
                    t_fahrt=t_fahrt, dur_fahrt=1.20, ziel=ziel, t_um=t_um))
    if raum is not None:
        s.add(Sprite(raum, W // 2, int(H * 0.760), t0=t_um + 0.34, dur=0.60,
                     from_scale=0.62, from_off=(0, 130), ease="back"))
    return s


def sc_ams(kopf, hero, faz, faz2, dur=7.0, seed=0, t_glow=2.8,
           name_a="AMS lite", name_b="AMS 2 Pro"):
    """Beide AMS nebeneinander, danach blitzen die vier Rollenplaetze auf."""
    s = Scene(dur, out="scale", inn="blur")
    deko_hg(s)
    s.add(txt(kopf, Y_KOPF_G, "medium", S_KLEIN, 0.04, mode="word", span=0.46,
              dur=0.22, order="ltr", seed=370 + seed))
    s.add(txt(hero, Y_HERO_G, "black", S_HERO, 0.52, span=0.22,
              seed=380 + seed, upper=True))

    # Das AMS lite ist in der Frontansicht hochkant - es sitzt deshalb
    # etwas hoeher, damit die Namenspille darunter frei bleibt.
    b_lite, b_pro = 400, 530
    cx_l, cy_l = int(W * 0.255), int(H * 0.405)
    cx_p, cy_p = int(W * 0.727), int(H * 0.455)
    s.add(Sprite(geraet_sprite(G.ams_lite(b_lite)), cx_l, cy_l, t0=0.20,
                 dur=0.68, from_scale=0.58, from_off=(-150, 90)))
    s.add(Sprite(geraet_sprite(G.ams2_pro(b_pro)), cx_p, cy_p, t0=0.75,
                 dur=0.68, from_scale=0.58, from_off=(150, 90)))
    s.add(Sprite(pill_sprite(name_a, size=40), cx_l, int(H * 0.618), t0=1.35,
                 dur=0.34, from_scale=0.6, from_off=(0, 26), ease="back"))
    s.add(Sprite(pill_sprite(name_b, size=40), cx_p, int(H * 0.618), t0=1.55,
                 dur=0.34, from_scale=0.6, from_off=(0, 26), ease="back"))

    ringe = G.slots_lite(cx_l, cy_l, b_lite) + G.slots_pro(cx_p, cy_p, b_pro)
    s.add(GlowEl(ringe, t0=t_glow, step=0.15, halten=1.6))

    s.add(txt(faz, 0.712, "medium", S_KLEIN, dur - 2.55, mode="word",
              span=0.40, dur=0.22, order="ltr", seed=390 + seed))
    s.add(txt(faz2, 0.778, "black", 128, dur - 1.95, span=0.24,
              seed=400 + seed, upper=True))
    return s


def sc_kamera(kopf, hero, faz, faz2, dur=5.0, seed=0):
    """Kurzer Blick durch die eingebaute Kamera."""
    s = Scene(dur, out="scale", inn="blur")
    deko_hg(s)
    s.add(txt(kopf, Y_KOPF, "medium", S_KLEIN, 0.04, mode="word", span=0.44,
              dur=0.22, order="ltr", seed=410 + seed))
    s.add(txt(hero, Y_HERO, "black", S_HERO, 0.50, span=0.22,
              seed=420 + seed, upper=True))
    s.add(KameraEl(W // 2, int(H * 0.470), 880, t0=0.30, dur=0.70,
                   span=max(dur - 0.30, 1.0)))
    s.add(txt(faz, Y_FAZ, "medium", S_KLEIN, dur - 2.45, mode="word",
              span=0.40, dur=0.22, order="ltr", seed=430 + seed))
    s.add(txt(faz2, Y_FAZ2, "black", 128, dur - 1.85, span=0.24,
              seed=440 + seed, upper=True))
    return s


def sc_teaser(kopf, hero, bar_text="", dur=3.6):
    """Cliffhanger auf das naechste Video der Reihe."""
    s = Scene(dur, out="blur", inn="blur")
    deko_hg(s)
    s.add(txt(kopf, 0.252, "medium", 78, 0.04, mode="word", span=0.30,
              dur=0.24, order="ltr", seed=450))
    s.add(txt(hero, 0.332, "black", 158, 0.42, span=0.22, seed=451,
              upper=True))
    s.add(RotEl(B.spool_sprite(460, fila=(206, 168, 74),
                               body=(214, 214, 218)),
                W // 2, int(H * 0.545), t0=0.90, dur=0.55, spin=26.0))
    if bar_text:
        s.add(Bar(bar_text, int(H * 0.760), S_BAR, t0=1.55))
    return s


def sc_cta_comment(kopf="Kommentier", wort="FIX",
                   faz="und ich schreib dir", faz2="woran es liegt", dur=4.5):
    """Comment-Bait-CTA: 'Kommentier "WORT"' + Auflösung."""
    s = Scene(dur, out="blur", inn="blur")
    s.add(txt(kopf, 0.28, "medium", 84, 0.05, mode="word",
              span=0.2, dur=0.24, order="ltr", seed=80))
    s.add(txt(f"\u201e{wort}\u201c", 0.355, "black", 170, 0.42, span=0.2, seed=81,
              upper=True))
    s.add(RotEl(gear(420, ACCENT, 13, grad=False), W // 2, int(H * 0.53),
                t0=0.95, dur=0.5, spin=11.0))
    s.add(txt(faz, 0.685, "medium", S_KLEIN, 1.70,
              mode="word", span=0.4, dur=0.22, order="ltr", seed=82))
    s.add(txt(faz2, 0.748, "black", 124, 2.25, span=0.24, seed=83, upper=True))
    return s


def sc_cta_follow(handle="3D-Druck Tipps", faz="neue Tipps",
                  tage="Di · Do · So", zeit="19:30", dur=5.4):
    """Follow-CTA mit Posting-Rhythmus. Letzte Szene, kein Out-Effekt.
       Die Einsatzzeiten skalieren mit der Dauer - spricht der Sprecher die
       Zeile schnell, wird die Szene kurz und darf nichts abschneiden."""
    s = Scene(dur, out="none", inn="blur")
    f = min(1.0, max(0.34, (dur - 0.5) / 4.9))
    s.add(K.TextElement(
        K.Line([K.Run("folg", "medium", 78),
                K.Run(handle, "bolditalic", 78)], int(H * 0.20), gap=22),
        t0=0.05, mode="word", span=0.30 * f, dur=0.24, order="ltr", seed=90))
    s.add(RotEl(gear(560, (34, 34, 34), 14), W // 2, int(H * 0.44),
                t0=0.60 * f, dur=0.60, spin=-8.0))
    s.add(Sprite(B.brick(112), W // 2, int(H * 0.44), t0=0.86 * f, dur=0.44,
                 from_scale=0.4, from_off=(0, 30), ease="back"))
    s.add(txt(faz, 0.665, "medium", S_KLEIN, 1.60 * f, mode="word",
              span=0.3 * f, dur=0.22, order="ltr", seed=91))
    s.add(txt(tage, 0.728, "black", 132, 2.10 * f, span=0.22 * f, seed=92,
              upper=True))
    s.add(txt(zeit, 0.800, "bold", 96, 2.70 * f, span=0.18 * f, seed=93,
              color=(120, 120, 120)))
    return s


# =========================================================
#  JSON -> Szenenliste
# =========================================================
def _geraet(name, breite):
    """Rohbild eines Geraets aus dem JSON-Kuerzel."""
    if name == "pro_heiss":
        return G.ams2_pro(breite, hitze=True)
    if name == "spool":
        return B.spool_sprite(breite)
    return {"a1": G.a1_mini, "p1s": G.p1s, "p2s": G.p2s,
            "lite": G.ams_lite, "pro": G.ams2_pro}[name](breite)


def _raum(c):
    """Bauraum-Platte aus dem JSON-Abschnitt, None wenn keiner gesetzt ist."""
    if not c:
        return None
    sh, _ = P.with_shadow(G.bauraum(c.get("breite", 600), c["mm"],
                                    c.get("vergleich"), c.get("name")),
                          off=(0, 18), blur=26, alpha=78)
    return sh


def build_from_json(data):
    """Baut die Szenenliste aus der JSON.

    Zwei Formen sind moeglich:
      "blocks"  - die kompakte Tippliste (ein Thema pro Block)
      "scenes"  - die ausfuehrliche Form mit den Typen
                  sektion | pfad | setting | sim | block
    "durations" ueberschreibt die Dauer jeder Szene der Reihe nach.
    Genau darueber wird das Video auf eine fertige Tonspur gezogen.
    """
    global DEKO
    DEKO = data.get("deko", "zahnrad")
    durs = list(data.get("durations", []))
    idx = [0]

    def D(default):
        i = idx[0]
        idx[0] += 1
        return float(durs[i]) if i < len(durs) else default

    S = []
    if "hook" in data:
        h = data["hook"]
        S.append(sc_hook(h["kopf"], h["hero"], h.get("bar", ""),
                         D(h.get("dur", 3.7)), h.get("sim"),
                         geraet=_geraet(h["geraet"], h.get("geraet_breite", 620))
                         if h.get("geraet") else None))

    for b in data.get("blocks", []):
        S.append(sc_sektion(b["nummer"], b["befehl"], b["nummer"], D(2.25)))
        rows = [tuple(r) for r in b["rows"]] if b.get("rows") else None
        pills = [tuple(p) for p in b["pills"]] if b.get("pills") else None
        S.append(sc_block(
            b["kopf"], b["hero"], rows, b.get("befehl"),
            b["faz"], b["faz2"], seed=b["nummer"],
            pills=pills, bullets=b.get("bullets"),
            phone=b.get("phone", False), dur=D(b.get("dur", 5.3)),
            card_titel=b.get("karte", "Einstellungen")))

    for i, c in enumerate(data.get("scenes", [])):
        typ = c.get("typ", "setting")
        if typ == "sektion":
            S.append(sc_sektion(c["nummer"], c["befehl"], c["nummer"],
                                D(c.get("dur", 2.25))))
        elif typ == "klickpfad":
            S.append(sc_klickpfad(c["kopf"], c["hero"], c["schritte"],
                                  D(c.get("dur", 5.4))))
        elif typ == "pfad":
            S.append(sc_pfad(c["kopf"], c["hero"], c["steps"],
                             D(c.get("dur", 5.0))))
        elif typ == "setting":
            S.append(sc_setting(
                c["kopf"], c["hero"], [tuple(r) for r in c["rows"]],
                c.get("karte", "Einstellungen"), c.get("highlight", 0),
                c["faz"], c["faz2"], seed=i,
                dropdown=c.get("dropdown"), drop_t0=c.get("drop_t0", 2.1),
                arrow=c.get("pfeil", True), dur=D(c.get("dur", 7.0)),
                chevrons=tuple(c.get("chevrons", ())),
                dim=tuple(c.get("dim", ()))))
        elif typ == "sim":
            S.append(sc_sim(c["kopf"], c["hero"], c["mode"],
                            c["faz"], c["faz2"], seed=i,
                            dur=D(c.get("dur", 6.5)), label=c.get("label")))
        elif typ == "marke":
            S.append(sc_marke(c["kopf"], c["hero"], c["faz"], c["faz2"],
                              D(c.get("dur", 5.6))))
        elif typ == "geraet":
            S.append(sc_geraet(
                c["kopf"], c["hero"],
                geraet_sprite(_geraet(c["modell"], c.get("breite", 700))),
                raum=_raum(c.get("raum")), faz=c.get("faz"),
                faz2=c.get("faz2"), dur=D(c.get("dur", 6.8)), seed=i,
                t_um=c.get("t_um", 3.2)))
        elif typ == "schwenk":
            S.append(sc_schwenk(
                c["kopf"], c["hero"],
                geraet_sprite(_geraet(c["a"], c.get("breite", 700))),
                geraet_sprite(_geraet(c["b"], c.get("breite", 700))),
                raum=_raum(c.get("raum")), dur=D(c.get("dur", 9.0)), seed=i,
                t_fahrt=c.get("t_fahrt", 3.4), t_um=c.get("t_um", 5.9)))
        elif typ == "ams":
            S.append(sc_ams(c["kopf"], c["hero"], c["faz"], c["faz2"],
                            dur=D(c.get("dur", 7.0)), seed=i,
                            t_glow=c.get("t_glow", 2.8)))
        elif typ == "kamera":
            S.append(sc_kamera(c["kopf"], c["hero"], c["faz"], c["faz2"],
                               dur=D(c.get("dur", 5.0)), seed=i))
        elif typ == "teaser":
            S.append(sc_teaser(c["kopf"], c["hero"], c.get("bar", ""),
                               D(c.get("dur", 3.6))))
        elif typ == "block":
            rows = [tuple(r) for r in c["rows"]] if c.get("rows") else None
            S.append(sc_block(
                c["kopf"], c["hero"], rows, c.get("befehl"),
                c["faz"], c["faz2"], seed=i,
                bullets=c.get("bullets"), phone=c.get("phone", False),
                dur=D(c.get("dur", 5.3)),
                card_titel=c.get("karte", "Einstellungen"),
                bullet_t0=c.get("bullet_t0", 1.10),
                bullet_step=c.get("bullet_step", 0.45)))
        else:
            raise ValueError(f"Unbekannter Szenentyp: {typ}")

    if "cta_comment" in data:
        c = data["cta_comment"]
        S.append(sc_cta_comment(c["kopf"], c["wort"], c["faz"], c["faz2"],
                                D(c.get("dur", 4.5))))
    if "cta_follow" in data:
        c = data["cta_follow"]
        S.append(sc_cta_follow(c["handle"], c.get("faz", "neue Tipps"),
                                c.get("tage", "Di · Do · So"),
                                c.get("zeit", "19:30"), D(c.get("dur", 5.4))))
    return S


# =========================================================
#  Render
# =========================================================
def render(scenes, a, b, out_dir):
    os.makedirs(f"{out_dir}/frames", exist_ok=True)
    starts, acc = [], 0
    for s in scenes:
        starts.append(acc)
        acc += int(round(s.dur * FPS))
    for i in range(a, min(b, len(scenes))):
        s = scenes[i]
        n = int(round(s.dur * FPS))
        for k in range(n):
            s.render(k / FPS).save(f"{out_dir}/frames/f{starts[i]+k:05d}.png")
        print(f"Szene {i:2d}: {n:3d} Frames  f{starts[i]:05d}..f{starts[i]+n-1:05d}",
              flush=True)
    return acc


def loudnorm_filter(audio, target=-14.0, tp=-1.5, lra=11.0):
    """Zweistufiges loudnorm: erst messen, dann mit den Messwerten filtern.
       Einstufig verfehlt das Ziel regelmaessig um 2-3 LU."""
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", audio,
         "-af", f"loudnorm=I={target}:TP={tp}:LRA={lra}:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    try:
        m = json.loads(out[out.rindex("{"):out.rindex("}") + 1])
        return (f"loudnorm=I={target}:TP={tp}:LRA={lra}"
                f":measured_I={m['input_i']}:measured_TP={m['input_tp']}"
                f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
                f":offset={m['target_offset']}:linear=true")
    except (ValueError, KeyError):
        print("Messung fehlgeschlagen, einstufige Normalisierung")
        return f"loudnorm=I={target}:TP={tp}:LRA={lra}"


ZIEL = None           # wird aus dem JSON-Pfad gesetzt: Video landet daneben


def mux(name, out_dir, audio=None, normalize=True):
    """audio: Pfad zu einer Sprach-/Musikspur. None -> stummes Video.
       normalize: auf -14 LUFS ziehen, den Zielwert von TikTok."""
    outdir = os.environ.get("TTV_OUTDIR") or ZIEL or "/mnt/user-data/outputs"
    os.makedirs(outdir, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-framerate", "30",
           "-i", f"{out_dir}/frames/f%05d.png"]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
            "-preset", "medium", "-movflags", "+faststart"]
    if audio:
        if normalize:
            cmd += ["-af", loudnorm_filter(audio) + ",apad=pad_dur=1.4"]
        else:
            cmd += ["-af", "apad=pad_dur=1.4"]
        cmd += ["-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest"]
    cmd += [f"{outdir}/{name}.mp4"]
    subprocess.run(cmd, check=True)
    print("fertig:", f"{outdir}/{name}.mp4", "(mit Ton)" if audio else "(stumm)")


def audiopfad(data, json_path):
    """Tonspur aus der JSON, relativ zur JSON-Datei aufgeloest."""
    aud = data.get("audio")
    if not aud:
        return None
    if not os.path.isabs(aud):
        aud = os.path.join(os.path.dirname(os.path.abspath(json_path)), aud)
    if not os.path.exists(aud):
        print("Tonspur nicht gefunden:", aud)
        sys.exit(1)
    return aud


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__ or "Nutzung: python3 video.py <skript.json> <prep|render a b|mux>")
        sys.exit(1)
    json_path = sys.argv[1]
    cmd = sys.argv[2]
    ZIEL = os.path.dirname(os.path.abspath(json_path))
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    name = data["name"]
    out_dir = os.environ.get("TTV_WORKDIR", "/home/claude") + f"/work_{name}"
    sc = build_from_json(data)
    if cmd == "info":
        tot = sum(int(round(s.dur * FPS)) for s in sc)
        print("Szenen:", len(sc), " Frames:", tot, " Länge:", round(tot / FPS, 2), "s")
    elif cmd == "render":
        a, b = int(sys.argv[3]), int(sys.argv[4])
        render(sc, a, b, out_dir)
    elif cmd == "check":
        d = f"{out_dir}/frames"
        n = sorted(int(x[1:6]) for x in os.listdir(d))
        s = set(n)
        gaps = [i for i in range(n[0], n[-1] + 1) if i not in s]
        print("Frames:", len(n), " Lücken:", gaps if gaps else "keine")
    elif cmd == "mux":
        aud = audiopfad(data, json_path)
        mux(name, out_dir, aud, data.get("audio_normalize", True))
    elif cmd == "segments":
        SY.zeige(audiopfad(data, json_path))
    elif cmd == "sync":
        aud = audiopfad(data, json_path)
        counts = data.get("sync")
        if not counts:
            print("Feld \"sync\" fehlt: pro Szene die Zahl der Sprechabschnitte.")
            sys.exit(1)
        try:
            durs, segs, total = SY.dauern(aud, counts)
        except ValueError as e:
            print("Passt nicht:", e)
            print("Zum Nachschauen:  python video.py <json> segments")
            sys.exit(1)
        data["durations"] = durs
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("Dauern geschrieben:", durs)
        print(f"Gesamt {sum(durs):.2f} s (Ton {total:.2f} s)")
    else:
        print("Unbekannter Befehl:", cmd)
