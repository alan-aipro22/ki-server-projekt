"""Rendert ein Video aus seiner JSON, in Etappen wie in SKILL.md beschrieben.

Ruft scripts/video.py als Unterprozess auf. Phase 3/4 (LLM, Vertonung) kommen
später hier hinein: vor dem Rendern wird die JSON erzeugt und ggf. synchronisiert.
"""
import os
import re
import subprocess

ETAPPE = 4          # Szenen pro Aufruf (siehe SKILL.md, Schritt 2)
TELEGRAM_LIMIT = 48 * 1024 * 1024   # Bots dürfen max. 50 MB hochladen


def _video_py(cfg, json_pfad, *args):
    cmd = [cfg["PY"], "video.py", json_pfad, *map(str, args)]
    env = dict(os.environ,
               TTV_FONTDIR=cfg["TTV_FONTDIR"],
               TTV_WORKDIR=cfg["TTV_WORKDIR"],
               TTV_OUTDIR=cfg["TTV_OUTDIR"],
               PYTHONIOENCODING="utf-8")
    p = subprocess.run(cmd, cwd=cfg["SCRIPTS_DIR"], env=env,
                       capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[2:])} fehlgeschlagen:\n"
                           f"{(p.stdout + p.stderr)[-800:]}")
    return p.stdout


def json_fuer(cfg, name):
    """videos/<name>/<name>.json. Nur einfache Namen, kein Pfad-Trick."""
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", name or ""):
        raise ValueError("Ungültiger Name (nur Buchstaben, Zahlen, _ und -).")
    pfad = os.path.join(cfg["VIDEOS_DIR"], name, f"{name}.json")
    if not os.path.isfile(pfad):
        raise FileNotFoundError(f"Keine Skript-Datei: videos/{name}/{name}.json")
    return pfad


def verfuegbar(cfg):
    out = []
    for n in sorted(os.listdir(cfg["VIDEOS_DIR"])):
        if os.path.isfile(os.path.join(cfg["VIDEOS_DIR"], n, f"{n}.json")):
            out.append(n)
    return out


def rendern(cfg, name, fortschritt=lambda text: None):
    """Gibt den Pfad zum fertigen MP4 zurück."""
    pfad = json_fuer(cfg, name)
    os.makedirs(cfg["TTV_OUTDIR"], exist_ok=True)

    info = _video_py(cfg, pfad, "info")
    m = re.search(r"Szenen:\s*(\d+).*Länge:\s*([\d.]+)", info)
    if not m:
        raise RuntimeError("Konnte Szenenzahl nicht lesen:\n" + info[-400:])
    n, laenge = int(m.group(1)), float(m.group(2))
    fortschritt(f"{n} Szenen, {laenge:.0f} s Video")

    for a in range(0, n, ETAPPE):
        b = min(a + ETAPPE, n)
        fortschritt(f"Rendere Szenen {a}–{b} von {n}")
        _video_py(cfg, pfad, "render", a, b)

    check = _video_py(cfg, pfad, "check")
    if "Lücken: keine" not in check:
        raise RuntimeError("Lücken im Render:\n" + check[-400:])

    fortschritt("Encodiere MP4")
    _video_py(cfg, pfad, "mux")
    mp4 = os.path.join(cfg["TTV_OUTDIR"], f"{name}.mp4")
    if not os.path.isfile(mp4):
        raise RuntimeError(f"MP4 fehlt nach mux: {mp4}")
    return mp4


def fuer_telegram(mp4):
    """Wenn das MP4 über dem Bot-Limit liegt, eine kleinere Vorschau bauen."""
    if os.path.getsize(mp4) <= TELEGRAM_LIMIT:
        return mp4, False
    klein = mp4[:-4] + "_vorschau.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp4,
                    "-vf", "scale=540:-2", "-c:v", "libx264", "-crf", "28",
                    "-preset", "fast", "-c:a", "aac", "-b:a", "96k",
                    "-movflags", "+faststart", klein], check=True)
    return klein, True
