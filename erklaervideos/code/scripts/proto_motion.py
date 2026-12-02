#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vergleichsrender: dieselbe Szene links wie bisher, rechts mit den
   Motion-Bausteinen aus motion.py. Nur zum Anschauen, kein Sendematerial."""
import os, subprocess
from PIL import Image
import video as V
import motion as M

ROWS = [("Bambu Cool Plate SuperTack", "45 °C"), ("Cool Plate/PLA Plate", "35 °C"),
        ("Textured PEI Plate", "55 °C"), ("Düse", "220 °C")]
KOPF = "beim Generic PLA steht die Düse auf"
FAZ, FAZ2 = "wechselst du das Filament, wechseln", "die Werte mit"
DUR, FPS = 5.0, 30
OUT = "../.work/proto"


def alt():
    return V.sc_setting(KOPF, "220 Grad", ROWS, "Drucktemperatur", 3,
                        FAZ, FAZ2, dur=DUR)


def neu():
    s = V.Scene(DUR, out="none", inn="blur")
    s.add(V.txt(KOPF, V.Y_KOPF, "medium", V.S_KLEIN, 0.04, mode="word",
                span=0.44, dur=0.22, order="ltr", seed=5))
    s.add(M.CountEl(220, V.Y_HERO, V.S_HERO, t0=0.55, dur=0.95, suffix=" Grad"))
    card, anch = V.settings_card(ROWS, "Drucktemperatur", angle=0.0, highlight=3)
    cy = int(V.H * 0.475)
    s.add(V.Sprite(card, V.W // 2, cy, t0=0.10, dur=0.7, from_scale=0.55,
                   from_off=(0, -150)))
    s.add(M.SweepEl(card, V.W // 2, cy, t0=1.25, dur=0.6))
    ax, ay = anch[3]
    s.add(V.ArrowEl((int(V.W * 0.10), int(V.H * 0.655)),
                    (V.W // 2 - card.width // 2 + ax - 18,
                     cy - card.height // 2 + ay), t0=1.15, dur=0.6, bow=0.24))
    s.add(V.txt(FAZ, V.Y_FAZ, "medium", V.S_KLEIN, DUR - 2.45, mode="word",
                span=0.40, dur=0.22, order="ltr", seed=6))
    s.add(V.txt(FAZ2, V.Y_FAZ2, "black", 128, DUR - 1.85, span=0.24, seed=7,
                upper=True))
    return s


def main():
    os.makedirs(OUT, exist_ok=True)
    a, b = alt(), neu()
    n = int(DUR * FPS)
    for k in range(n):
        t = k / FPS
        ia = a.render(t).resize((540, 960), Image.LANCZOS)
        ib = M.drift(b.render(t), t, DUR).resize((540, 960), Image.LANCZOS)
        sheet = Image.new("RGB", (1080, 960), "white")
        sheet.paste(ia, (0, 0))
        sheet.paste(ib, (540, 0))
        sheet.save(f"{OUT}/f{k:04d}.png")
        if k % 30 == 0:
            print(f"Frame {k}/{n}", flush=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
                    "-i", f"{OUT}/f%04d.png", "-c:v", "libx264", "-pix_fmt",
                    "yuv420p", "-crf", "18",
                    "../.work/proto_motion.mp4"], check=True)
    print("fertig: .work/proto_motion.mp4")


if __name__ == "__main__":
    main()
