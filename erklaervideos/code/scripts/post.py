#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Standbild-Posts fuer WhatsApp-Kanal, Instagram und Pinterest,
im Look der Videos. Gesteuert per JSON, Ausgabe <name>.png.

  python post.py posts.json          alle Posts
  python post.py posts.json 2        nur Post Nr. 2

Zwei Formate ueber "format":
  "post"  1080x1350 (4:5)  WhatsApp-Kanal und Instagram
  "pin"   1080x1620 (2:3)  Pinterest - andere Seitenverhaeltnisse
                           ranken dort messbar schlechter
"""
import os, sys, json
from PIL import Image, ImageDraw
import kinetic as K
import parts as P
import bambu as B
import printer as PR
import geraete as G
import video as V

PW = 1080
FORMATE = {"post": 1350, "pin": 1620}
PH = 1350

# y-Raster in % der Hoehe, damit beide Formate dasselbe Layout teilen.
Y_BROW = 0.052
Y_HERO = 0.158
Y_MITTE = 0.488
Y_FAZ, Y_FAZ2 = 0.778, 0.848
Y_MERKE = 0.906
Y_FUSS = 0.958

# Eine klare Rangfolge: der Hero dominiert, alles andere ordnet sich
# deutlich unter. Zwei fast gleich grosse Zeilen zerreissen den Blick.
S_HERO, S_FAZ, S_FAZ2 = 158, 52, 92
S_BROW, S_LABEL = 42, 44

# Sicherheitsrand: die Feeds runden die Ecken ab und beschneiden knapp.
MAXW = 0.84


def hintergrund():
    img = Image.new("RGB", (PW, PH), K.BG)
    d = ImageDraw.Draw(img)
    ox, oy = K.GRID_X // 2, K.GRID_Y // 2
    xs = list(range(ox, PW + 1, K.GRID_X))
    ys = list(range(oy, PH + 1, K.GRID_Y))
    step = K.DASH + K.GAP
    for x in xs:
        for y in range(0, PH, step):
            d.line([(x, y), (x, min(y + K.DASH, PH))], fill=K.GRID_LINE, width=2)
    for y in ys:
        for x in range(0, PW, step):
            d.line([(x, y), (min(x + K.DASH, PW), y)], fill=K.GRID_LINE, width=2)
    for x in xs:
        for y in ys:
            d.ellipse([x - K.DOT_R, y - K.DOT_R, x + K.DOT_R, y + K.DOT_R],
                      fill=K.GRID_DOT)
    return img


def deko(img):
    """Zwei unscharfe Deko-Formen wie in den Videoszenen, aber heller:
       im kuerzeren Format nehmen sie sonst zu viel Flaeche ein."""
    setze(img, V.gear(520, (226, 226, 226), 14, grad=False, shadow=False,
                      blur=18), 14, 96)
    setze(img, V.gear(650, (229, 229, 229), 12, grad=False, shadow=False,
                      blur=22), 1066, PH - 158)


def setze(img, sprite, cx, cy):
    img.paste(sprite, (int(cx - sprite.width / 2), int(cy - sprite.height / 2)),
              sprite)


def zeile(img, text, y, weight, size, color=K.INK, upper=False, maxw=MAXW):
    if not text:
        return
    ln = K.Line([K.Run(text, weight, size, color=color, upper=upper)],
                int(PH * y), maxw=maxw)
    _male(img, ln)


def _satz(text, akzent, size):
    """Sucht Groesse und Zeilenfall der Headline: erst eine Stufe kleiner
       einzeilig, erst dann zweizeilig. Wuerde stattdessen die
       Auto-Verkleinerung greifen, landete der Hero unter der Groesse der
       Fazit-Zeile und die Rangfolge im Bild waere zerstoert.
       Rueckgabe: (Zeilen, Schriftgroesse)."""
    limit = PW * MAXW
    for s in (size, int(size * 0.86), int(size * 0.76)):
        if K.F("black", s).getlength(text.upper()) <= limit:
            return [text], s
    woerter = text.split()
    s = int(size * 0.80)
    if len(woerter) < 2:
        return [text], s
    f = K.F("black", s)
    best = None
    for i in range(1, len(woerter)):
        a, b = " ".join(woerter[:i]), " ".join(woerter[i:])
        # Splits, die das Akzentwort zerschneiden, verlieren es als
        # Farbtupfer - die kommen nur zum Zug, wenn es keine Alternative gibt.
        heil = not akzent or (akzent.lower() in a.lower()
                              or akzent.lower() in b.lower())
        rang = (0 if heil else 1, max(f.getlength(a.upper()),
                                      f.getlength(b.upper())))
        if best is None or rang < best[0]:
            best = (rang, a, b)
    return [best[1], best[2]], s


def hero(img, text, akzent, y=Y_HERO, size=S_HERO):
    """Headline, ein Wort optional in Terrakotta. Der Akzent ist der
       einzige Farbtupfer im Bild - genau das macht ihn zum Blickfang."""
    if not text:
        return
    zeilen, size = _satz(text, akzent, size)
    zh = size * 1.04 / PH
    # Zweizeilig braucht der Block mehr Luft nach oben, sonst stoesst er
    # an die Themen-Pille.
    y = y if len(zeilen) == 1 else y + 0.055
    y0 = y - zh * (len(zeilen) - 1) / 2
    for k, z in enumerate(zeilen):
        if akzent and akzent.lower() in z.lower():
            i = z.lower().index(akzent.lower())
            vor, mitte, nach = z[:i], z[i:i + len(akzent)], z[i + len(akzent):]
            runs = []
            if vor:
                runs.append(K.Run(vor, "black", size, color=K.INK, upper=True))
            runs.append(K.Run(mitte, "black", size, color=K.ACCENT, upper=True))
            if nach:
                runs.append(K.Run(nach, "black", size, color=K.INK, upper=True))
        else:
            runs = [K.Run(z, "black", size, color=K.INK, upper=True)]
        _male(img, K.Line(runs, int(PH * (y0 + k * zh)), gap=0, maxw=MAXW))


def _male(img, ln):
    d = ImageDraw.Draw(img)
    for u in ln.units("word"):
        r = u["run"]
        d.text((u["x"], u["top"]), u["text"], font=K.F(r.weight, r.size),
               fill=r.color)


def brow(img, text):
    """Dunkle Pille ganz oben statt einer grauen Kleinzeile - sie traegt
       das Thema und setzt gleich im ersten Blick Kontrast."""
    if not text:
        return
    setze(img, V.pill_sprite(text, size=S_BROW), PW // 2, int(PH * Y_BROW))


def merke(img, text):
    """Dezenter Merk-Hinweis. Speichern ist auf Pinterest das staerkste
       Signal, und der Hinweis darauf kostet nur eine kleine Zeile."""
    if not text:
        return
    zeile(img, text, Y_MERKE, "medium", 40, color=(120, 120, 120))


def fusszeile(img, handle):
    mark = P.mark_sprite(70, (26, 26, 26), pointed=False)
    f = K.F("semi", 42)
    d = ImageDraw.Draw(img)
    tw = d.textlength(handle, font=f)
    gap = 18
    x0 = (PW - (mark.width + gap + tw)) / 2
    y = int(PH * Y_FUSS)
    setze(img, mark, x0 + mark.width / 2, y)
    d.text((x0 + mark.width + gap, y), handle, font=f, fill=(70, 70, 70),
           anchor="lm")


def label(img, text, cx, cy):
    setze(img, V.pill_sprite(text, size=S_LABEL), cx, cy)


def _kopfteil(p, img):
    brow(img, p.get("eyebrow", ""))
    if p.get("kopf"):
        zeile(img, p["kopf"], Y_BROW + 0.026, "medium", 52, color=(95, 95, 95))
    hero(img, p["hero"], p.get("akzent"))


def _fussteil(p, img):
    zeile(img, p.get("faz", ""), Y_FAZ, "medium", S_FAZ, color=(70, 70, 70))
    zeile(img, p.get("faz2", ""), Y_FAZ2, "black", S_FAZ2, upper=True)
    merke(img, p.get("merke", ""))
    fusszeile(img, p.get("handle", "3D-Druck Tipps"))


# =========================================================
#  Die drei Post-Typen
# =========================================================
def post_tipp(p, img):
    _kopfteil(p, img)
    rows = [tuple(r) for r in p["rows"]]
    card, _ = V.settings_card(rows, p.get("karte", "Einstellungen"),
                              angle=0.0, highlight=p.get("highlight"))
    setze(img, card, PW // 2, int(PH * Y_MITTE))
    _fussteil(p, img)


def post_ankuendigung(p, img):
    _kopfteil(p, img)
    if p.get("geraet"):
        bild = V.geraet_sprite(V._geraet(p["geraet"], p.get("breite", 540)))
        setze(img, bild, PW // 2, int(PH * Y_MITTE))
    elif p.get("sim"):
        setze(img, PR.stage(p["sim"], 0.82, 1.0, scale=p.get("skala", 1.0)),
              PW // 2, int(PH * Y_MITTE))
    _fussteil(p, img)


def _sim(mode, t, breite, zoom):
    """Simulationsbild, optional auf einen Ausschnitt gezoomt. In der
       Totale sind feine Unterschiede - Blasen in der Wand etwa - bei
       zwei Bildern nebeneinander schlicht nicht mehr zu erkennen."""
    im = PR.frame(mode, t, 1.0)
    if zoom:
        w, h = im.size
        im = im.crop((int(w * zoom[0]), int(h * zoom[1]),
                      int(w * zoom[2]), int(h * zoom[3])))
    f = breite / im.width
    im = im.resize((int(im.width * f), int(im.height * f)), Image.LANCZOS)
    sh, _ = P.with_shadow(im, off=(0, 18), blur=26, alpha=70)
    return sh


def post_vergleich(p, img):
    _kopfteil(p, img)
    zoom = p.get("zoom")
    if zoom:
        br = p.get("breite", 430)
        a = _sim(p["a"], p.get("t_a", 0.95), br, zoom)
        b = _sim(p["b"], p.get("t_b", 0.95), br, zoom)
    else:
        sk = p.get("skala", 0.56)
        a = PR.stage(p["a"], p.get("t_a", 0.95), 1.0, scale=sk)
        b = PR.stage(p["b"], p.get("t_b", 0.95), 1.0, scale=sk)
    # Beide auf gleicher Hoehe - versetzt liesse sich der Unterschied
    # nicht mehr direkt vergleichen.
    cy = int(PH * Y_MITTE)
    setze(img, a, int(PW * 0.262), cy)
    setze(img, b, int(PW * 0.738), cy)
    ly = cy + a.height // 2 - 4
    label(img, p.get("label_a", "vorher"), int(PW * 0.262), ly)
    label(img, p.get("label_b", "nachher"), int(PW * 0.738), ly)
    _fussteil(p, img)


BAUER = {"tipp": post_tipp, "ankuendigung": post_ankuendigung,
         "vergleich": post_vergleich}


def baue(p):
    global PH
    PH = FORMATE[p.get("format", "post")]
    V.DEKO = p.get("deko", "zahnrad")
    img = hintergrund()
    deko(img)
    typ = p.get("typ", "tipp")
    if typ not in BAUER:
        raise ValueError(f"Unbekannter Post-Typ: {typ}")
    BAUER[typ](p, img)
    return img


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    pfad = sys.argv[1]
    data = json.load(open(pfad, encoding="utf-8"))
    posts = data["posts"]
    if len(sys.argv) > 2:
        posts = [posts[int(sys.argv[2])]]
    out = os.environ.get("TTV_OUTDIR") or os.path.dirname(os.path.abspath(pfad))
    os.makedirs(out, exist_ok=True)
    for p in posts:
        img = baue(p)
        ziel = os.path.join(out, f"{p['name']}.png")
        img.save(ziel)
        print(f"fertig: {ziel}  ({img.width}x{img.height})", flush=True)


if __name__ == "__main__":
    main()
