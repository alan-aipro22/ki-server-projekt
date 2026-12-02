#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vertont die stumme 'Speed 300 / gedruckt 143'-Animation aus dunkel.py auf
die echte ElevenLabs-Aufnahme.

dunkel.py ist nicht szenenbasiert wie video.py, sondern eine einzige
durchgehende Zeitachse mit fest verdrahteten Zeitpunkten (T0/T1 je
Ueberschrift, Messwert-Panels, Formel, MERKE ...). Statt jede einzelne
Konstante nachzuziehen, wird hier die ganze Zeitachse zeitlich verzerrt:
zehn Ankerpunkte der stummen 28s-Fassung werden auf die zehn erkannten
Sprechabschnitte der Aufnahme gemappt (per Wortzeiten aus Whisper), dazwischen
linear interpoliert. dunkel.frame(t) bleibt unveraendert und wird einfach
mit der verzerrten Zeit aufgerufen.

  python speed_voice.py test      Kontaktbogen
  python speed_voice.py render    Frames + Mux mit Ton
"""
import os, sys, subprocess
import numpy as np
from PIL import Image
import dunkel as D

FPS = 30
AUDIO = "../audio/ElevenLabs_2026-10-09T13_01_11_Jay Wayne - Wise University Professor_pvc_sp104_s50_sb75_se47_b_m2.mp3"
OUT_DIR = "../videos/insta_speed_volumen"
FRAMES = "../.work/speed_voice_frames"

# Ankerpunkte in der stummen Fassung (Start jeder der zehn Sprechzeilen,
# aus den T0-Werten in dunkel.py), plus Gesamtlaenge am Ende.
OLD_PTS = [0.0, 1.45, 3.0, 6.65, 9.05, 11.15, 14.15, 18.7, 21.15, 24.55, 28.0]

# Dieselben zehn Zeilen, Startzeit in der echten Aufnahme (Whisper-Wortzeiten,
# siehe .work/speed_words.json), plus Audiolaenge am Ende.
NEW_PTS = [0.0, 2.8, 5.88, 8.86, 12.58, 15.84, 19.5, 24.8, 27.76, 31.36, 35.60]

NEW_DUR = NEW_PTS[-1]


def warp(t):
    """Neue Zeit (Aufnahme) -> alte Zeit (stumme Animation)."""
    if t <= NEW_PTS[0]:
        return OLD_PTS[0]
    for i in range(len(NEW_PTS) - 1):
        a, b = NEW_PTS[i], NEW_PTS[i + 1]
        if t <= b or i == len(NEW_PTS) - 2:
            x = (t - a) / max(b - a, 1e-6)
            return OLD_PTS[i] + (OLD_PTS[i + 1] - OLD_PTS[i]) * min(max(x, 0), 1)
    return OLD_PTS[-1]


def frame(t):
    return D.frame(warp(t))


def test():
    zeiten = [0.3, 3.5, 6.5, 9.5, 13.0, 16.5, 20.0, 22.5, 25.5, 28.5, 32.0, 35.0]
    bogen = Image.new("RGB", (270 * 6, 480 * 2))
    for i, z in enumerate(zeiten):
        bogen.paste(frame(z).resize((270, 480), Image.LANCZOS),
                    ((i % 6) * 270, (i // 6) * 480))
    bogen.save("../.work/speed_voice_test.png")
    print("Kontaktbogen: .work/speed_voice_test.png")


def render(a=0, b=None):
    os.makedirs(FRAMES, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    n = int(NEW_DUR * FPS) + 1
    b = n if b is None else min(b, n)
    for k in range(a, b):
        frame(k / FPS).save(f"{FRAMES}/f{k:04d}.png")
        if k % 30 == 0:
            print(f"Frame {k}/{n}", flush=True)


def mux():
    stumm = os.path.join(OUT_DIR, "_stumm.mp4")
    ziel = os.path.join(OUT_DIR, "speed_volumen.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
                    "-i", f"{FRAMES}/f%04d.png", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                    stumm], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", stumm, "-i", AUDIO,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", ziel], check=True)
    os.remove(stumm)
    print("fertig:", ziel)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "test"
    if cmd == "test":
        test()
    elif cmd == "render":
        render(*(int(x) for x in sys.argv[2:4]))
    elif cmd == "mux":
        mux()
