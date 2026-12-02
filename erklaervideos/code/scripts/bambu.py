#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bambu-Lab-Bausteine: Logo, drehbare Deko-Formen, Bambu-Studio-UI-Felder.

Deko-Formen: Zahnrad, Filamentrolle, Zackenstern. Jedes Video waehlt
ueber das JSON-Feld "deko" eine davon, damit die Reihe nicht
immer gleich aussieht.
"""
import os, re, math, random
from PIL import Image, ImageDraw, ImageFilter
import parts as P

ASSETS = os.environ.get(
    "TTV_ASSETS",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                 "Bilder für Videos"))

GREEN = (37, 157, 65)
CARD_BG = (45, 45, 45)
BOX_BG = (58, 58, 58)
BOX_LINE = (98, 98, 98)
LABEL = (198, 198, 198)
VALUE = (245, 245, 245)
UNIT = (148, 148, 148)
HAIRLINE = (74, 74, 74)

UNITS = {"mm", "mm/s", "%", "°C", "s", "mm³", "°", "g", "min"}

_cache = {}


# =========================================================
#  Logo-Assets  (nie rotieren - das ist eine Wortmarke)
# =========================================================
def _load(fname):
    if fname not in _cache:
        _cache[fname] = Image.open(os.path.join(ASSETS, fname)).convert("RGBA")
    return _cache[fname]


def _fit(im, width=None, height=None):
    if width:
        h = max(int(im.height * width / im.width), 1)
        return im.resize((int(width), h), Image.LANCZOS)
    h = int(height)
    return im.resize((max(int(im.width * h / im.height), 1), h), Image.LANCZOS)


def wordmark(width, color=None):
    """Bambu-Lab-Wortmarke. color=None -> Originalfarbe."""
    im = _fit(_load("BambuLab_logo.svg.webp"), width=width)
    if color:
        tint = Image.new("RGBA", im.size, tuple(color) + (255,))
        tint.putalpha(im.getchannel("A"))
        im = tint
    return im


def brick(height, color=None):
    """Nur das Bambu-Zeichen (die zwei Balken), gruen im Original."""
    im = _load("bambulablogo.webp")
    bb = im.getchannel("A").getbbox()
    if bb:
        im = im.crop(bb)
    im = _fit(im, height=height)
    if color:
        tint = Image.new("RGBA", im.size, tuple(color) + (255,))
        tint.putalpha(im.getchannel("A"))
        im = tint
    return im


# =========================================================
#  Zahnrad  (darf rotieren - abstrakte Form, keine Marke)
# =========================================================
def gear_alpha(size, teeth=12, hub=0.30):
    key = ("gear", int(size), teeth, hub)
    if key in _cache:
        return _cache[key]
    S = int(size)
    ss = 2
    im = Image.new("L", (S * ss, S * ss), 0)
    d = ImageDraw.Draw(im)
    c = S * ss / 2.0
    R = c * 0.98
    root = R * 0.79
    d.ellipse([c - root, c - root, c + root, c + root], fill=255)
    half = math.radians(360.0 / teeth) * 0.30
    for i in range(teeth):
        a = i * 2 * math.pi / teeth
        pts = []
        for sgn, rad in ((-1, root * 0.96), (-1, R), (1, R), (1, root * 0.96)):
            w = half if rad < R else half * 0.62
            ang = a + sgn * w
            pts.append((c + rad * math.cos(ang), c + rad * math.sin(ang)))
        d.polygon(pts, fill=255)
    hr = R * hub
    d.ellipse([c - hr, c - hr, c + hr, c + hr], fill=0)
    im = im.resize((S, S), Image.LANCZOS)
    _cache[key] = im
    return im


def _body(a, color, grad=True, shadow=True, blur=0.0):
    """Aus einer Alphamaske ein Sprite mit Verlauf und Schlagschatten."""
    S = a.size[0]
    pad = int(S * 0.30) if shadow else 4
    can = Image.new("RGBA", (S + pad * 2, S + pad * 2), (0, 0, 0, 0))
    if shadow:
        m = Image.new("L", can.size, 0)
        m.paste(a, (pad + int(S * 0.05), pad + int(S * 0.085)))
        m = m.filter(ImageFilter.GaussianBlur(S * 0.075))
        sh = Image.new("RGBA", can.size, (125, 125, 125, 255))
        sh.putalpha(m.point(lambda v: int(v * 0.50)))
        can.alpha_composite(sh)
    body = Image.new("RGBA", (S, S), tuple(color) + (255,))
    if grad:
        g = Image.new("L", (1, S))
        for y in range(S):
            g.putpixel((0, y), int(96 - 78 * y / S))
        light = Image.new("RGBA", (S, S), (255, 255, 255, 0))
        light.putalpha(g.resize((S, S)).point(lambda v: int(v * 0.32)))
        body.alpha_composite(light)
    body.putalpha(a)
    can.alpha_composite(body, (pad, pad))
    if blur > 0:
        can = can.filter(ImageFilter.GaussianBlur(blur))
    return can


def gear_sprite(size, color=(30, 30, 30), teeth=12, grad=True, shadow=True,
                blur=0.0):
    return _body(gear_alpha(size, teeth), color, grad, shadow, blur)


# =========================================================
#  Zackenstern  (scharfe Spitzen, klar anders als das Zahnrad)
# =========================================================
def star_alpha(size, points=16, inner=0.64):
    key = ("star", int(size), points, inner)
    if key in _cache:
        return _cache[key]
    S = int(size)
    ss = 2
    im = Image.new("L", (S * ss, S * ss), 0)
    d = ImageDraw.Draw(im)
    c = S * ss / 2.0
    R = c * 0.98
    pts = []
    for i in range(points * 2):
        rad = R if i % 2 == 0 else R * inner
        a = math.pi * i / points - math.pi / 2
        pts.append((c + rad * math.cos(a), c + rad * math.sin(a)))
    d.polygon(pts, fill=255)
    im = im.resize((S, S), Image.LANCZOS)
    _cache[key] = im
    return im


def star_sprite(size, color=(30, 30, 30), points=16, grad=True, shadow=True,
                blur=0.0):
    return _body(star_alpha(size, points), color, grad, shadow, blur)


# =========================================================
#  Filamentrolle  (von vorn gesehen - dreht sich von Natur aus)
# =========================================================
def spool_sprite(size, fila=(37, 157, 65), body=(212, 212, 212),
                 shadow=True, blur=0.0, windings=48):
    """Rolle in Frontansicht: Flansch, gewickeltes Filament, Kernloecher."""
    S = int(size)
    ss = 2
    W2 = S * ss
    im = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = W2 / 2.0
    R = c * 0.98

    def circ(r, fill):
        d.ellipse([c - r, c - r, c + r, c + r], fill=fill)

    circ(R, tuple(body) + (255,))                       # Flansch
    d.ellipse([c - R, c - R, c + R, c + R],
              outline=tuple(int(v * 0.80) for v in body) + (255,),
              width=max(int(R * 0.035), 2))
    circ(R * 0.88, tuple(fila) + (255,))                # gewickeltes Filament
    dark = tuple(int(v * 0.78) for v in fila) + (255,)
    for i in range(windings):                            # Wicklungen andeuten
        a = 2 * math.pi * i / windings
        d.line([(c + R * 0.50 * math.cos(a), c + R * 0.50 * math.sin(a)),
                (c + R * 0.87 * math.cos(a), c + R * 0.87 * math.sin(a))],
               fill=dark, width=max(int(R * 0.020), 2))
    circ(R * 0.46, tuple(body) + (255,))                # Kern
    for k in range(6):                                   # Kernloecher
        a = 2 * math.pi * k / 6 + 0.26
        hx, hy = c + R * 0.31 * math.cos(a), c + R * 0.31 * math.sin(a)
        hr = R * 0.082
        d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(0, 0, 0, 0))
    circ(R * 0.135, (0, 0, 0, 0))                        # Mittelloch

    im = im.resize((S, S), Image.LANCZOS)
    if not shadow:
        return im.filter(ImageFilter.GaussianBlur(blur)) if blur > 0 else im
    sh, pad = P.with_shadow(im, off=(int(S * 0.03), int(S * 0.055)),
                            blur=int(max(S * 0.055, 3)), alpha=105)
    return sh.filter(ImageFilter.GaussianBlur(blur)) if blur > 0 else sh


# =========================================================
#  Bambu-Studio-Settings-Panel
# =========================================================
_UNIT_RE = re.compile(r"^(.*?)\s*(mm/s|mm³|°C|mm|min|%|°|s|g)$")


def split_unit(val):
    """'0,25 mm' -> ('0,25','mm');  '155°' -> ('155','°');  'aus' -> ('aus','')."""
    v = str(val)
    m = _UNIT_RE.match(v)
    if m and m.group(1) and m.group(1)[-1].isdigit():
        return m.group(1), m.group(2)
    return v, ""


def is_dropdown(val):
    return not any(ch.isdigit() for ch in str(val))


def studio_card(w, rows, title, f_body, f_small, f_title, f_unit,
                radius=30, logo_h=26, highlight=None, dropdown=None,
                chevrons=(), dim=()):
    """Dunkle Karte im Bambu-Studio-Layout: Label links, Wertfeld rechts.

    highlight: Zeilenindex, der gruen umrandet und aufgehellt wird.
    dim:       Zeilen, die das Programm sperrt (z. B. Randbreite,
               solange Randtyp auf Automatisch steht).
    chevrons:  Zeilen, die im Programm eine Auswahlliste sind,
               obwohl eine Zahl drinsteht (z. B. "50%").
    dropdown:  {"row": i, "options": [...], "sel": j, "open": 0..1}
               klappt unter der Zeile eine Auswahlliste auf, wie im Programm.
    Rueckgabe: (Bild, Ankerliste). Ein Anker ist die linke Mitte des
    Wertfelds und dient als Ziel fuer einen Pfeil.
    """
    pad = 38
    row_h = int(f_body.size * 2.40)
    head_h = int(f_title.size * 1.5) + 26
    foot_h = logo_h + 30
    card_h = pad + head_h + len(rows) * row_h + foot_h + pad // 2

    # Platz fuer die aufgeklappte Liste, die ueber den Kartenrand hinausragt
    over = 0
    if dropdown:
        n = len(dropdown["options"])
        opt_h = int(f_body.size * 1.75)
        panel_h = int((n * opt_h + 20) * dropdown.get("open", 1.0))
        drop_top = pad + head_h + 4 + dropdown["row"] * row_h + row_h
        over = max(0, drop_top + panel_h + 20 - card_h)

    h = card_h + over
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, w - 1, card_h - 1], radius=radius,
                        fill=CARD_BG + (255,))

    # --- Sektionskopf: Icon + Titel + Haarlinie (wie in Bambu Studio) ---
    y = pad
    ic = int(f_title.size * 0.92)
    d.rounded_rectangle([pad, y + 4, pad + ic, y + 4 + ic], radius=5,
                        outline=(190, 190, 190, 255), width=3)
    d.line([(pad + ic * .26, y + 4 + ic * .34), (pad + ic * .74, y + 4 + ic * .34)],
           fill=(190, 190, 190, 255), width=3)
    d.line([(pad + ic * .26, y + 4 + ic * .62), (pad + ic * .74, y + 4 + ic * .62)],
           fill=(190, 190, 190, 255), width=3)
    d.text((pad + ic + 20, y), title, font=f_title, fill=VALUE + (255,))
    ly = y + head_h - 16
    d.line([(pad, ly), (w - pad, ly)], fill=HAIRLINE + (255,), width=2)
    d.line([(pad, ly), (pad + 96, ly)], fill=GREEN + (255,), width=4)

    # --- Zeilen: Label links, Wertfeld rechts ---
    box_w = int(w * 0.32)
    box_h = int(f_body.size * 1.56)
    y = pad + head_h + 4
    anchors = []
    for i, (lab, val) in enumerate(rows):
        on = (highlight == i)
        aus = (i in dim)
        num, unit = split_unit(val)
        d.text((pad, y + (row_h - box_h) / 2 + (box_h - f_body.size * 1.22) / 2),
               lab, font=f_body,
               fill=((110, 110, 110) if aus else (VALUE if on else LABEL)) + (255,))
        bx = w - pad - box_w
        by = y + (row_h - box_h) // 2
        d.rounded_rectangle([bx, by, bx + box_w, by + box_h], radius=8,
                            fill=((70, 70, 70) if on else
                                  (50, 50, 50) if aus else BOX_BG) + (255,),
                            outline=(GREEN if on else
                                     (72, 72, 72) if aus else BOX_LINE) + (255,),
                            width=3 if on else 2)
        tx = bx + 18
        if is_dropdown(val) or i in chevrons:
            cy = by + box_h / 2
            cc = (GREEN if on else UNIT) + (255,)
            d.line([(tx, cy - 4), (tx + 9, cy + 5)], fill=cc, width=3)
            d.line([(tx + 9, cy + 5), (tx + 18, cy - 4)], fill=cc, width=3)
            tx += 30
        ty = by + (box_h - f_body.size * 1.22) / 2
        d.text((tx, ty), num, font=f_body,
               fill=((112, 112, 112) if aus else VALUE) + (255,))
        if unit:
            uw = d.textlength(unit, font=f_unit)
            d.text((bx + box_w - 16 - uw, by + (box_h - f_unit.size * 1.22) / 2),
                   unit, font=f_unit, fill=UNIT + (255,))
        anchors.append((bx, by + box_h // 2))
        y += row_h

    # --- Fuss: Bambu-Zeichen + Schriftzug, unrotiert ---
    fy = card_h - pad // 2 - foot_h + 10
    bm = brick(logo_h)
    card.alpha_composite(bm, (pad, fy))
    d.text((pad + bm.width + 16, fy + (logo_h - f_small.size * 1.22) / 2),
           "Bambu Studio", font=f_small, fill=UNIT + (255,))

    # --- Aufgeklappte Auswahlliste, schwebt ueber allem ---
    if dropdown and dropdown.get("open", 1.0) > 0.02:
        op = dropdown["options"]
        sel = dropdown.get("sel", 0)
        prog = dropdown.get("open", 1.0)
        opt_h = int(f_body.size * 1.75)
        bx = w - pad - box_w
        top = pad + head_h + 4 + dropdown["row"] * row_h + row_h - 6
        ph = int((len(op) * opt_h + 20) * prog)
        pw = box_w
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dl = ImageDraw.Draw(lay)
        dl.rounded_rectangle([bx, top, bx + pw, top + ph], radius=10,
                             fill=(64, 64, 64, 255), outline=GREEN + (255,), width=3)
        for k, o in enumerate(op):
            oy = top + 10 + k * opt_h
            if oy + opt_h > top + ph - 4:
                break
            if k == sel:
                dl.rounded_rectangle([bx + 8, oy - 2, bx + pw - 8, oy + opt_h - 6],
                                     radius=7, fill=(37, 157, 65, 210))
            dl.text((bx + 18, oy + (opt_h - f_body.size * 1.32) / 2), o,
                    font=f_body, fill=VALUE + (255,))
        sh, spad = P.with_shadow(lay, off=(0, 10), blur=18, alpha=130)
        card.alpha_composite(sh, (-spad, -spad))

    return card, anchors



# =========================================================
#  Klickbare Oberflaechen-Ausschnitte fuer den Menuepfad
# =========================================================
def _panel(w, h, radius=22):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=CARD_BG + (255,))
    return im, d


def ui_objekte(w, f_body, f_title, state=0):
    """Kopfzeile 'Prozess' mit dem Umschalter Global / Objekte."""
    h = int(f_title.size * 2.5)
    im, d = _panel(w, h)
    pad = 30
    cy = h // 2
    ic = int(f_title.size * 0.86)
    d.rounded_rectangle([pad, cy - ic // 2, pad + ic, cy + ic // 2], radius=5,
                        outline=(190, 190, 190, 255), width=3)
    d.text((pad + ic + 18, cy - f_title.size * 0.62), "Prozess", font=f_title,
           fill=VALUE + (255,))

    seg = ["Global", "Objekte"]
    sw = int(w * 0.20)
    sh = int(f_body.size * 1.7)
    x = w - pad - sw * 2 - 8
    tap = None
    for i, name in enumerate(seg):
        on = (state == 1 and i == 1) or (state == 0 and i == 0)
        bx = x + i * (sw + 8)
        d.rounded_rectangle([bx, cy - sh // 2, bx + sw, cy + sh // 2], radius=sh // 2,
                            fill=(GREEN if on else (66, 66, 66)) + (255,))
        tw = d.textlength(name, font=f_body)
        d.text((bx + (sw - tw) / 2, cy - f_body.size * 0.60), name, font=f_body,
               fill=(VALUE if on else (168, 168, 168)) + (255,))
        if i == 1:
            tap = (bx + sw // 2, cy)
    return im, tap


def ui_baum(w, f_body, f_title, state=0):
    """Objektbaum: Druckplatte mit dem ausgewaehlten Bauteil."""
    row = int(f_body.size * 2.0)
    h = int(f_body.size * 1.5) + row * 2 + 30
    im, d = _panel(w, h)
    pad = 30
    d.text((pad, 18), "Name", font=f_body, fill=UNIT + (255,))
    d.line([(pad, 18 + f_body.size * 1.35), (w - pad, 18 + f_body.size * 1.35)],
           fill=HAIRLINE + (255,), width=2)

    y = int(f_body.size * 1.5) + 22
    d.polygon([(pad + 4, y + row * .40), (pad + 18, y + row * .40),
               (pad + 11, y + row * .56)], fill=(170, 170, 170, 255))
    d.text((pad + 30, y + row * 0.22), "Druckplatte 1", font=f_body,
           fill=LABEL + (255,))

    y += row
    if state == 1:
        d.rounded_rectangle([pad - 6, y + 4, w - pad + 6, y + row - 4], radius=8,
                            fill=(74, 74, 74, 255))
    d.text((pad + 46, y + row * 0.22), "Körper1", font=f_body,
           fill=(VALUE if state == 1 else LABEL) + (255,))
    bs = int(f_body.size * 1.15)
    bx = w - pad - bs * 3
    d.rounded_rectangle([bx, y + (row - bs) // 2, bx + bs, y + (row + bs) // 2],
                        radius=5, fill=(GREEN if state == 1 else (78, 78, 78)) + (255,))
    if state == 1:
        c = (bx + bs / 2, y + row / 2)
        d.line([(c[0] - bs * .26, c[1]), (c[0] - bs * .06, c[1] + bs * .22),
                (c[0] + bs * .28, c[1] - bs * .24)], fill=VALUE + (255,),
               width=max(int(bs * .13), 3), joint="curve")
    d.rounded_rectangle([w - pad - bs * 1.6, y + (row - bs) // 2,
                         w - pad, y + (row + bs) // 2], radius=4,
                        fill=(24, 24, 24, 255))
    nw = d.textlength("1", font=f_body)
    d.text((w - pad - bs * 0.8 - nw / 2, y + row * 0.22), "1", font=f_body,
           fill=VALUE + (255,))
    return im, (int(w * 0.32), y + row // 2)


def ui_filamente(w, f_body, f_title, state=0):
    """Zeile 'Projekt Filamente' mit zwei Slots. Getippt wird auf die
       drei Punkte rechts am ersten Slot - dort geht das Menue auf."""
    slot_h = int(f_body.size * 2.0)
    h = int(f_title.size * 1.9) + slot_h + 34
    im, d = _panel(w, h)
    pad = 30

    ic = int(f_title.size * 0.86)
    cy = pad + ic // 2
    d.rounded_rectangle([pad, pad, pad + ic, pad + ic], radius=5,
                        outline=(190, 190, 190, 255), width=3)
    d.text((pad + ic + 18, pad - f_title.size * 0.12), "Projekt Filamente",
           font=f_title, fill=VALUE + (255,))
    for k, sym in enumerate(("+", "−")):
        bx = w - pad - 46 - k * 56
        d.text((bx, pad - f_title.size * 0.10), sym, font=f_title,
               fill=(170, 170, 170, 255))

    y = pad + int(f_title.size * 1.5)
    sw = (w - pad * 2 - 18) // 2
    tap = None
    for i in range(2):
        bx = pad + i * (sw + 18)
        d.rounded_rectangle([bx, y, bx + sw, y + slot_h], radius=8,
                            fill=BOX_BG + (255,), outline=BOX_LINE + (255,), width=2)
        bs = int(f_body.size * 1.25)
        d.rounded_rectangle([bx + 10, y + (slot_h - bs) // 2, bx + 10 + bs,
                             y + (slot_h + bs) // 2], radius=4,
                            fill=((24, 24, 24) if i == 0 else (214, 196, 74)) + (255,))
        nw = d.textlength(str(i + 1), font=f_body)
        d.text((bx + 10 + bs / 2 - nw / 2, y + (slot_h - f_body.size * 1.28) / 2),
               str(i + 1), font=f_body,
               fill=(VALUE if i == 0 else (26, 26, 26)) + (255,))
        cx0 = bx + 20 + bs
        ccy = y + slot_h / 2
        d.line([(cx0, ccy - 4), (cx0 + 9, ccy + 5)], fill=UNIT + (255,), width=3)
        d.line([(cx0 + 9, ccy + 5), (cx0 + 18, ccy - 4)], fill=UNIT + (255,), width=3)
        d.text((cx0 + 32, y + (slot_h - f_body.size * 1.28) / 2), "PLA Basic",
               font=f_body, fill=VALUE + (255,))
        # die drei Punkte
        dx = bx + sw - 38
        heiss = (state == 1 and i == 0)
        if heiss:
            r = int(f_body.size * 0.95)
            d.ellipse([dx - r + 8, ccy - r, dx + r + 8, ccy + r],
                      fill=(GREEN) + (255,))
        for k in range(3):
            px = dx - 14 + k * 14
            d.ellipse([px - 3, ccy - 3, px + 3, ccy + 3],
                      fill=(VALUE if heiss else (176, 176, 176)) + (255,))
        if i == 0:
            tap = (int(dx + 8), int(ccy))
    return im, tap


def ui_menue(w, eintraege, sel, f_body, state=0):
    """Kontextmenue, wie es nach den drei Punkten aufgeht."""
    row = int(f_body.size * 1.95)
    mw = int(w * 0.56)
    h = row * len(eintraege) + 22
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0 = (w - mw) // 2
    d.rounded_rectangle([x0, 0, x0 + mw, h - 1], radius=12,
                        fill=(64, 64, 64, 255), outline=BOX_LINE + (255,), width=2)
    tap = None
    for i, e in enumerate(eintraege):
        y = 11 + i * row
        on = (state == 1 and i == sel)
        if on:
            d.rounded_rectangle([x0 + 8, y + 3, x0 + mw - 8, y + row - 3],
                                radius=8, fill=GREEN + (255,))
        d.text((x0 + 26, y + (row - f_body.size * 1.30) / 2), e, font=f_body,
               fill=VALUE + (255,))
        if i == len(eintraege) - 1:                    # Untermenue-Pfeil
            ax = x0 + mw - 30
            acy = y + row / 2
            d.line([(ax - 5, acy - 8), (ax + 4, acy)], fill=UNIT + (255,), width=3)
            d.line([(ax + 4, acy), (ax - 5, acy + 8)], fill=UNIT + (255,), width=3)
        if i == sel:
            tap = (int(x0 + mw * 0.38), int(y + row / 2))
    return im, tap


def ui_reiter(w, tabs, sel, f_body, state=0, titel=None, f_titel=None):
    """Reiterleiste, der gewaehlte Reiter bekommt die gruene Linie.
       Mit titel bekommt sie eine Fensterueberschrift darueber."""
    kopf = int(f_titel.size * 1.7) if titel else 0
    h = int(f_body.size * 2.8) + kopf
    im, d = _panel(w, h)
    pad = 26
    if titel:
        d.text((pad, kopf * 0.22 - 4), titel, font=f_titel, fill=VALUE + (255,))
        d.line([(pad, kopf - 6), (w - pad, kopf - 6)], fill=HAIRLINE + (255,),
               width=2)
    widths = [d.textlength(t, font=f_body) for t in tabs]
    # Wenige Reiter stehen im Programm links beieinander, nicht gespreizt.
    frei = w - 2 * pad - sum(widths)
    n = max(len(tabs) - 1, 1)
    gap = min(int(f_body.size * 1.15), frei / n)
    x, cy = pad, kopf + (h - kopf) // 2
    tap = None
    for i, t in enumerate(tabs):
        on = (state == 1 and i == sel)
        d.text((x, cy - f_body.size * 0.66), t, font=f_body,
               fill=(VALUE if on else (156, 156, 156)) + (255,))
        if on:
            d.line([(x - 4, cy + f_body.size * 0.80),
                    (x + widths[i] + 4, cy + f_body.size * 0.80)],
                   fill=GREEN + (255,), width=5)
        if i == sel:
            tap = (int(x + widths[i] / 2), cy)
        x += widths[i] + gap
    return im, tap


def zeiger(size=64):
    """Mauszeiger als Pfeil, hell mit dunklem Rand - sichtbar auf beidem."""
    ss = 3
    S = size * ss
    im = Image.new("RGBA", (S, int(S * 1.45)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(0, 0), (0, S * 1.16), (S * 0.29, S * 0.88), (S * 0.50, S * 1.38),
           (S * 0.70, S * 1.28), (S * 0.49, S * 0.80), (S * 0.86, S * 0.78)]
    d.polygon(pts, fill=(250, 250, 250, 255), outline=(26, 26, 26, 255),
              width=int(S * 0.055))
    im = im.resize((size, int(size * 1.45)), Image.LANCZOS)
    sh, _ = P.with_shadow(im, off=(2, 5), blur=7, alpha=120)
    return sh


# =========================================================
#  Scrollendes Bambu-Studio-Fenster (abstrakt, ohne lesbaren Text)
# =========================================================
CHIPS = [(76, 165, 100), (206, 168, 74), (214, 92, 74), (108, 132, 190)]


def _studio_panel(w, inner_h, seed):
    rnd = random.Random(seed)
    panel = Image.new("RGBA", (w, inner_h), (34, 34, 34, 255))
    d = ImageDraw.Draw(panel)
    pad = 22
    box_w = int(w * 0.30)

    # Reiterleiste oben, aktiver Reiter mit gruener Linie
    x, y = pad, 24
    for i in range(4):
        bw = rnd.randint(46, 78)
        col = (222, 222, 222, 255) if i == 1 else (122, 122, 122, 255)
        d.rounded_rectangle([x, y, x + bw, y + 13], radius=5, fill=col)
        if i == 1:
            d.line([(x - 4, y + 26), (x + bw + 4, y + 26)], fill=GREEN + (255,),
                   width=4)
        x += bw + 20
    y += 46
    d.line([(pad, y), (w - pad, y)], fill=(62, 62, 62, 255), width=2)
    y += 22

    # feste Abfolge statt Zufall: ueberwiegend Settings-Zeilen,
    # dazwischen Filament-Slots und ein Textabsatz
    kinds = ["rows", "chips", "rows", "rows", "para", "rows", "chips", "rows"]
    sec = 0
    while y < inner_h - 60:
        kind = kinds[sec % len(kinds)]
        sec += 1
        # Sektionskopf: Icon-Quadrat + Titelbalken + Haarlinie
        d.rounded_rectangle([pad, y, pad + 18, y + 18], radius=4,
                            outline=(150, 150, 150, 255), width=2)
        d.rounded_rectangle([pad + 28, y + 3, pad + 28 + rnd.randint(90, 150), y + 16],
                            radius=5, fill=(216, 216, 216, 255))
        y += 30
        d.line([(pad, y), (w - pad, y)], fill=(58, 58, 58, 255), width=2)
        y += 18

        if kind == "chips":
            # Filament-Slots: farbige Chips
            for _ in range(rnd.randint(2, 3)):
                d.rounded_rectangle([pad + 8, y, pad + 8 + rnd.randint(70, 120), y + 22],
                                    radius=6, fill=rnd.choice(CHIPS) + (255,))
                d.rounded_rectangle([pad + 140, y + 5, pad + 140 + rnd.randint(60, 120),
                                     y + 17], radius=5, fill=(118, 118, 118, 255))
                y += 34
            y += 12
            continue

        if kind == "para":
            # Absatz aus vollbreiten Balken
            for _ in range(rnd.randint(3, 5)):
                d.rounded_rectangle([pad + 8, y,
                                     pad + 8 + rnd.randint(int(w * .52), int(w * .90)),
                                     y + 13], radius=5, fill=(132, 132, 132, 255))
                y += 24
            y += 18
            continue

        for _ in range(rnd.randint(3, 5)):
            bh = 22
            d.rounded_rectangle([pad + 8, y + 5,
                                 pad + 8 + rnd.randint(int(w * .28), int(w * .46)),
                                 y + 17], radius=5, fill=(126, 126, 126, 255))
            bx = w - pad - box_w
            if rnd.random() < 0.18:
                d.rounded_rectangle([bx, y, bx + bh, y + bh], radius=4,
                                    outline=(120, 120, 120, 255), width=2)
            else:
                d.rounded_rectangle([bx, y, bx + box_w, y + bh], radius=5,
                                    fill=(52, 52, 52, 255),
                                    outline=(96, 96, 96, 255), width=2)
                d.rounded_rectangle([bx + 12, y + 7, bx + 12 + rnd.randint(22, 44),
                                     y + 15], radius=4, fill=(214, 214, 214, 255))
                d.rounded_rectangle([bx + box_w - 34, y + 8, bx + box_w - 12, y + 14],
                                    radius=3, fill=(122, 122, 122, 255))
            y += 34
        y += 20
    return panel


class StudioMock:
    """Bambu-Studio-Fenster auf hellem Sockel, scrollt langsam."""
    def __init__(self, w, h, seed=7):
        self.w, self.h = w, h
        self.panel = _studio_panel(w, int(h * 2.4), seed)
        self.mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(self.mask).rounded_rectangle([0, 0, w - 1, h - 1],
                                                    radius=26, fill=255)
        pw = int(w * 1.62)
        ped = Image.new("RGBA", (pw, int(h * 1.34)), (0, 0, 0, 0))
        d = ImageDraw.Draw(ped)
        px = (pw - int(w * 1.20)) // 2
        d.rounded_rectangle([px, int(h * 0.12), px + int(w * 1.20), int(h * 1.32)],
                            radius=int(w * 0.58), fill=(226, 226, 226, 255))
        self.ped = ped

    def frame(self, scroll):
        off = int(scroll * (self.panel.height - self.h))
        view = self.panel.crop((0, off, self.w, off + self.h))
        ph = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        ph.paste(view, (0, 0), self.mask)
        sh, pad = P.with_shadow(ph, off=(0, 26), blur=34, alpha=115)
        can = self.ped.copy()
        can.alpha_composite(sh, ((can.width - sh.width) // 2, -pad + 8))
        return can
