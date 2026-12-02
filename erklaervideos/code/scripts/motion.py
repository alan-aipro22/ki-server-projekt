#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motion-Graphics-Bausteine fuer die Video-Engine.

Dieselben El-Klassen wie in video.py (draw(img, t)), nur Effekte, die
Bewegung erzeugen statt nur Dinge einzublenden:

  CountEl   Zahl zaehlt hoch, statt fertig zu erscheinen
  SweepEl   Lichtstreifen laeuft einmal ueber ein Sprite
  PulseEl   Sprite atmet kurz auf (Aufmerksamkeit auf eine Zeile)
  drift     langsame Kamerafahrt ueber das fertige Bild
"""
import math
from PIL import Image, ImageDraw, ImageFilter
import kinetic as K

W, H = K.W, K.H


class CountEl:
    """Zahl zaehlt von 0 auf den Zielwert. Der Blick bleibt haengen, weil
       sich etwas bewegt - eine fertig eingeblendete Zahl liest man weg."""

    def __init__(self, ziel, y, size, t0=0.0, dur=0.8, suffix="", prefix="",
                 weight="black", color=K.INK, ease=2.2):
        self.ziel = ziel
        self.y = y
        self.size = size
        self.t0 = t0
        self.dur = dur
        self.suffix = suffix
        self.prefix = prefix
        self.weight = weight
        self.color = color
        self.ease = ease

    def draw(self, img, t):
        if t < self.t0:
            return
        p = min((t - self.t0) / self.dur, 1.0)
        p = 1 - (1 - p) ** self.ease
        wert = int(round(self.ziel * p))
        text = f"{self.prefix}{wert}{self.suffix}"
        ln = K.Line([K.Run(text, self.weight, self.size, color=self.color,
                           upper=True)], int(H * self.y))
        d = ImageDraw.Draw(img)
        for u in ln.units("word"):
            r = u["run"]
            d.text((u["x"], u["top"]), u["text"], font=K.F(r.weight, r.size),
                   fill=r.color)


class SweepEl:
    """Heller Streifen laeuft einmal schraeg ueber ein Sprite - der Blick
       folgt der Kante und landet auf der Karte."""

    def __init__(self, sprite, cx, cy, t0=0.0, dur=0.55, breite=260,
                 staerke=70):
        self.s = sprite
        self.cx, self.cy = cx, cy
        self.t0 = t0
        self.dur = dur
        self.breite = breite
        self.staerke = staerke

    def draw(self, img, t):
        if not (self.t0 <= t <= self.t0 + self.dur):
            return
        p = (t - self.t0) / self.dur
        w, h = self.s.size
        band = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(band)
        x = -self.breite + p * (w + self.breite * 2)
        d.polygon([(x, h), (x + self.breite, h),
                   (x + self.breite + h * 0.45, 0), (x + h * 0.45, 0)],
                  fill=self.staerke)
        band = band.filter(ImageFilter.GaussianBlur(26))
        # nur dort, wo das Sprite deckt - sonst leuchtet der Hintergrund mit
        band = Image.composite(band, Image.new("L", (w, h), 0),
                               self.s.getchannel("A").point(
                                   lambda v: 255 if v > 40 else 0))
        licht = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        licht.putalpha(band)
        img.paste(licht, (int(self.cx - w / 2), int(self.cy - h / 2)), licht)


class PulseEl:
    """Sprite wird einmal kurz groesser und wieder normal."""

    def __init__(self, sprite, cx, cy, t0=0.0, dur=0.45, staerke=0.05):
        self.s = sprite
        self.cx, self.cy = cx, cy
        self.t0 = t0
        self.dur = dur
        self.staerke = staerke

    def draw(self, img, t):
        if not (self.t0 <= t <= self.t0 + self.dur):
            return
        p = (t - self.t0) / self.dur
        sc = 1.0 + self.staerke * math.sin(math.pi * p)
        s = self.s.resize((int(self.s.width * sc), int(self.s.height * sc)),
                          Image.LANCZOS)
        img.paste(s, (int(self.cx - s.width / 2), int(self.cy - s.height / 2)), s)


def drift(img, t, dur, zoom=0.035, schub=(0, -18)):
    """Langsame Kamerafahrt ueber das fertige Bild. Ohne sie steht eine
       Szene mit Karte voellig still, sobald alles eingeblendet ist."""
    p = min(max(t / max(dur, 0.01), 0.0), 1.0)
    sc = 1.0 + zoom * p
    gw, gh = int(W * sc), int(H * sc)
    gross = img.resize((gw, gh), Image.LANCZOS)
    x = (gw - W) / 2 + schub[0] * p
    y = (gh - H) / 2 + schub[1] * p
    return gross.crop((int(x), int(y), int(x) + W, int(y) + H))
