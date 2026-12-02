#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Video auf eine fertige Tonspur ziehen.

Das Problem beim ersten Video: die Szenendauern standen fest, die
gesprochene Laenge wich pro Szene um Zehntelsekunden ab, und das
summierte sich bis zum Ende auf knapp eine Sekunde Versatz.

Hier laeuft es umgekehrt. Die Tonspur gibt den Takt vor: wir suchen
die Sprechpausen, ordnen jeder Szene ihre Sprechabschnitte zu und
legen die Szenengrenzen genau in die Mitte der Pausen dazwischen.
Damit kann sich nichts mehr aufsummieren.
"""
import subprocess, re, sys


def audio_dauer(pfad):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", pfad],
        capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def sprechabschnitte(pfad, noise=-38.0, minlen=0.55):
    """Liste von (start, ende) der gesprochenen Stellen."""
    dur = audio_dauer(pfad)
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", pfad,
         "-af", f"silencedetect=noise={noise}dB:d={minlen}", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8",
        errors="replace").stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]

    stillen = []
    for i, st in enumerate(starts):
        en = ends[i] if i < len(ends) else dur
        stillen.append((st, en))

    segs, cur = [], 0.0
    for st, en in stillen:
        if st > cur + 0.05:
            segs.append((cur, st))
        cur = en
    if dur > cur + 0.05:
        segs.append((cur, dur))
    return segs, dur


def dauern(pfad, counts, noise=-38.0, minlen=0.55, tail=0.90):
    """Szenendauern aus der Tonspur ableiten.

    counts: pro Szene die Anzahl Sprechabschnitte, die hineingehoeren.
    Rueckgabe: (dauern, segs, gesamtlaenge) oder wirft ValueError,
    wenn die Abschnittszahl nicht zur Erwartung passt.
    """
    segs, dur = sprechabschnitte(pfad, noise, minlen)
    if sum(counts) != len(segs):
        raise ValueError(
            f"{len(segs)} Sprechabschnitte gefunden, {sum(counts)} erwartet")

    # Szene i besitzt die Abschnitte [lo, hi)
    grenzen = [0.0]
    lo = 0
    for i, n in enumerate(counts):
        hi = lo + n
        if i < len(counts) - 1:
            ende_hier = segs[hi - 1][1]
            start_naechste = segs[hi][0]
            grenzen.append((ende_hier + start_naechste) / 2.0)
        lo = hi
    grenzen.append(dur + tail)
    return [round(grenzen[i + 1] - grenzen[i], 3)
            for i in range(len(counts))], segs, dur + tail


def zeige(pfad, noise=-38.0, minlen=0.55):
    segs, dur = sprechabschnitte(pfad, noise, minlen)
    print(f"Tonspur {dur:.2f} s, {len(segs)} Sprechabschnitte:")
    for i, (a, b) in enumerate(segs):
        print(f"  {i:2d}  {a:6.2f} - {b:6.2f}   ({b - a:4.2f} s)")
    return segs


if __name__ == "__main__":
    zeige(sys.argv[1])
