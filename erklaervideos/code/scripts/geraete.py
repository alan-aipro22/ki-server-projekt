#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bambu-Geraete als flache Illustrationen.

Nachgezeichnet nach den Herstellerfotos in "bilder für videos":
A1 mini, P1S, P2S, AMS lite, AMS 2 Pro. Dazu der Bauraum-Vergleich
und die Kamera-Ansicht aus dem Drucker.

Bewusst flach und reduziert - kein Rendering-Look, sondern dieselbe
Bildsprache wie der Rest des Videos. Gezeichnet wird immer auf einer
doppelt so grossen Leinwand und danach herunterskaliert; das gibt
saubere Kanten ohne Extra-Aufwand.
"""
import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter
import parts as P
import kinetic as K
import bambu as B

SS = 2                      # Supersampling

# ---- Farben ------------------------------------------------------------
# Helle Gehaeuse (A1 mini, AMS lite). Bewusst etwas dunkler als das echte
# Weiss - auf dem hellen Videohintergrund (#EBEBEB) wuerde reines Weiss
# verschwinden.
HELL    = (216, 216, 219)
HELL_M  = (194, 194, 199)
HELL_D  = (172, 172, 178)
HELL_DD = (150, 150, 157)

# gebuerstetes Metall (P2S)
STAHL   = (174, 175, 178)
STAHL_M = (152, 153, 157)
STAHL_D = (128, 129, 134)

# dunkles Gehaeuse (P1S, AMS 2 Pro)
KOHLE   = (88, 90, 95)
KOHLE_M = (70, 72, 77)
KOHLE_D = (54, 56, 60)

GLAS    = (46, 48, 52)      # Sichtfenster
GLAS_M  = (60, 63, 68)
GLAS_H  = (78, 82, 88)

TIEF    = (36, 37, 40)
BETT    = (58, 59, 62)
KANTE   = (150, 151, 156)
WEISS   = (247, 247, 249)
GRUEN   = (37, 157, 65)
WARM    = (222, 138, 58)
GOLD    = (198, 158, 74)
ROT     = (206, 74, 62)

_cache = {}


# =========================================================
#  Zeichen-Helfer  (Design-Einheiten -> 2x-Leinwand)
# =========================================================
def _neu(w, h):
    im = Image.new("RGBA", (int(w * SS), int(h * SS)), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _c(v):
    if v is None:
        return None
    return tuple(v) if len(v) == 4 else tuple(v) + (255,)


def _rr(d, box, r, fill=None, outline=None, w=2):
    d.rounded_rectangle([v * SS for v in box], radius=max(r * SS, 0),
                        fill=_c(fill), outline=_c(outline),
                        width=max(int(w * SS), 1))


def _re(d, box, fill=None, outline=None, w=2):
    d.rectangle([v * SS for v in box], fill=_c(fill), outline=_c(outline),
                width=max(int(w * SS), 1))


def _ell(d, box, fill=None, outline=None, w=2):
    d.ellipse([v * SS for v in box], fill=_c(fill), outline=_c(outline),
              width=max(int(w * SS), 1))


def _kreis(d, cx, cy, r, fill=None, outline=None, w=2):
    _ell(d, (cx - r, cy - r, cx + r, cy + r), fill, outline, w)


def _poly(d, pts, fill=None, outline=None, w=2):
    d.polygon([(x * SS, y * SS) for x, y in pts], fill=_c(fill),
              outline=_c(outline), width=max(int(w * SS), 1))


def _ln(d, pts, fill, w=2, joint=None):
    d.line([(x * SS, y * SS) for x, y in pts], fill=_c(fill),
           width=max(int(w * SS), 1), joint=joint)


def _txt(d, xy, text, weight, size, fill, anchor="mm", track=0.0):
    """Text in Design-Einheiten. track = Sperrung (Bambu setzt weit)."""
    f = K.F(weight, max(int(size * SS), 5))
    if track <= 0:
        d.text((xy[0] * SS, xy[1] * SS), text, font=f, fill=_c(fill),
               anchor=anchor)
        return
    tw = sum(f.getlength(ch) for ch in text) + track * SS * (len(text) - 1)
    x = xy[0] * SS
    if anchor[0] == "m":
        x -= tw / 2
    elif anchor[0] == "r":
        x -= tw
    for ch in text:
        d.text((x, xy[1] * SS), ch, font=f, fill=_c(fill),
               anchor="l" + anchor[1])
        x += f.getlength(ch) + track * SS


def _schere(im, k):
    """Bild senkrecht scheren: y' = y + k*x. Fuer Aufdrucke auf Seitenwaenden."""
    dy = abs(k) * im.width
    can = Image.new("RGBA", (im.width, int(im.height + dy) + 2), (0, 0, 0, 0))
    can.paste(im, (0, int(dy) if k < 0 else 0), im)
    return can.transform(can.size, Image.AFFINE, (1, 0, 0, -k, 1, 0),
                         resample=Image.BICUBIC)


def _fertig(im, breite):
    h = max(int(im.height * breite / im.width), 1)
    return im.resize((int(breite), h), Image.LANCZOS)


def _schrauben(d, xs, ys, r=5, farbe=HELL_DD):
    for x in xs:
        for y in ys:
            _kreis(d, x, y, r, fill=farbe)


# =========================================================
#  A1 mini  -  offener Bettschieber
# =========================================================
def a1_mini(breite=640):
    """Frontansicht des A1 mini: Sockel mit Display, Saeule, Trage,
       Druckkopf, Bett und der typische Kabelbogen."""
    key = ("a1", int(breite))
    if key in _cache:
        return _cache[key]
    im, d = _neu(1020, 1210)

    SA = (700, 292, 828, 1008)          # Saeule
    TR_Y0, TR_Y1 = 446, 508             # Trage
    TR_X0, TR_X1 = 118, 828
    KOPF = 424                          # Duesenmitte
    BASIS = (298, 1004, 884, 1154)

    # --- Kabelbogen zuerst, liegt hinter allem ---
    bog = []
    for i in range(41):
        t = i / 40
        u = 1 - t
        bog.append((u * u * 424 + 2 * u * t * 660 + t * t * 968,
                    u * u * 384 + 2 * u * t * 104 + t * t * 486))
    _ln(d, bog, TIEF, 11, joint="curve")
    _ln(d, [(968, 484), (968, 1040)], TIEF, 11)

    # --- Sockel ---
    _rr(d, BASIS, 26, fill=HELL)
    _rr(d, BASIS, 26, outline=HELL_DD, w=2)
    _rr(d, (BASIS[0] + 12, BASIS[1] + 8, BASIS[2] - 12, BASIS[1] + 30), 10,
        fill=HELL_M)                                    # obere Fase
    _ln(d, [(596, 1016), (596, 1146)], HELL_D, 3)       # Fuge Motorblock
    _rr(d, (BASIS[0] + 28, BASIS[3] - 16, BASIS[2] - 28, BASIS[3] - 4), 6,
        fill=HELL_D)                                    # Standfuss-Schatten

    # Display am Sockel, leicht angeschraegt wie beim Original
    _rr(d, (706, 1024, 866, 1140), 14, fill=TIEF)
    _rr(d, (718, 1036, 854, 1112), 8, fill=(64, 66, 70))
    _rr(d, (728, 1046, 812, 1056), 5, fill=(126, 128, 132))
    _rr(d, (728, 1064, 780, 1074), 5, fill=(104, 106, 110))
    _rr(d, (728, 1082, 796, 1092), 5, fill=(104, 106, 110))
    _kreis(d, 836, 1074, 11, fill=GRUEN)
    _txt(d, (786, 1126), "Bambu Lab", "semi", 15, (196, 198, 202))

    # --- Saeule ---
    _rr(d, SA, 18, fill=HELL)
    _rr(d, SA, 18, outline=HELL_DD, w=2)
    _rr(d, (SA[0] + 8, SA[1] + 14, SA[0] + 30, SA[3] - 22), 9, fill=HELL_M)
    _rr(d, (SA[2] - 26, SA[1] + 14, SA[2] - 8, SA[3] - 22), 8, fill=HELL_D)
    _schrauben(d, [SA[0] + 62], range(SA[1] + 96, SA[3] - 60, 118))

    # --- Bett auf dem Sockel ---
    # Der Y-Schlitten muss sichtbar sein, sonst schwebt das Bett ueber
    # dem Sockel statt darauf zu sitzen.
    _rr(d, (378, 962, 620, 1016), 10, fill=HELL_D)      # Y-Schlitten
    _rr(d, (392, 970, 606, 986), 6, fill=HELL_DD)
    _poly(d, [(178, 916), (646, 916), (674, 958), (144, 958)], fill=BETT)
    _re(d, (144, 956, 674, 978), fill=(44, 45, 48))     # Vorderkante
    for i in range(1, 10):                              # PEI-Struktur
        y = 920 + i * 3.8
        _ln(d, [(180 + i * 2.6, y), (644 - i * 2.8, y)], (74, 75, 79), 2)
    _ln(d, [(178, 916), (646, 916)], (98, 100, 104), 3)
    _ln(d, [(144, 976), (674, 976)], (30, 31, 34), 3)

    # --- Trage (Gantry) ---
    _rr(d, (TR_X0, TR_Y0, TR_X1, TR_Y1), 12, fill=HELL_M)
    _rr(d, (TR_X0, TR_Y0, TR_X1, TR_Y1), 12, outline=HELL_DD, w=2)
    _rr(d, (TR_X0 + 10, TR_Y0 + 20, TR_X1 - 10, TR_Y0 + 34), 6, fill=HELL_DD)
    _ln(d, [(TR_X0 + 8, TR_Y0 + 8), (TR_X1 - 8, TR_Y0 + 8)], HELL, 4)
    _schrauben(d, range(TR_X0 + 62, TR_X1 - 40, 96), [TR_Y0 + 44], r=4,
               farbe=(148, 149, 154))

    # linker Wischarm
    _rr(d, (126, TR_Y1 - 4, 168, 560), 9, fill=HELL_DD)
    _rr(d, (120, 556, 214, 596), 10, fill=(120, 121, 126))
    _rr(d, (150, 566, 206, 586), 5, fill=GOLD)

    # Elektronikkasten rechts an der Saeule
    _rr(d, (818, 424, 942, 552), 14, fill=HELL)
    _rr(d, (818, 424, 942, 552), 14, outline=HELL_D, w=2)
    _txt(d, (838, 448), "Bambu", "semi", 15, (128, 130, 134), anchor="lm")
    _txt(d, (838, 466), "Lab", "semi", 15, (128, 130, 134), anchor="lm")
    _txt(d, (900, 462), "A1", "black", 34, (86, 88, 92), anchor="mm")
    _txt(d, (900, 492), "mini", "semi", 16, (120, 122, 126), anchor="mm")
    _rr(d, (830, 512, 930, 540), 5, fill=HELL_M)

    # --- Druckkopf ---
    _rr(d, (356, 396, 492, 548), 16, fill=HELL)
    _rr(d, (356, 396, 492, 548), 16, outline=HELL_D, w=2)
    _rr(d, (366, 404, 482, 424), 7, fill=HELL_M)
    _kreis(d, KOPF, 466, 34, fill=(62, 63, 67))         # Luefteroeffnung
    _kreis(d, KOPF, 466, 26, fill=GOLD)
    _kreis(d, KOPF, 466, 12, fill=(74, 62, 44))
    for k in range(5):                                  # Fluegel
        a = math.radians(k * 72 + 18)
        _ln(d, [(KOPF + math.cos(a) * 13, 466 + math.sin(a) * 13),
                (KOPF + math.cos(a) * 24, 466 + math.sin(a) * 24)],
            (150, 122, 66), 4)
    _txt(d, (KOPF, 522), "Bambu Lab", "semi", 14, (132, 134, 138))
    # Filamenteinlauf oben
    _rr(d, (KOPF - 16, 344, KOPF + 16, 400), 8, fill=HELL_M)
    _rr(d, (KOPF - 10, 330, KOPF + 10, 352), 5, fill=HELL_DD)
    # Hotend
    _rr(d, (KOPF - 34, 540, KOPF + 34, 576), 8, fill=(56, 57, 61))
    _rr(d, (KOPF - 30, 546, KOPF + 30, 560), 4, fill=WARM)
    _poly(d, [(KOPF - 17, 574), (KOPF + 17, 574), (KOPF + 7, 596),
              (KOPF - 7, 596)], fill=(40, 41, 44))

    out = _fertig(im, breite)
    _cache[key] = out
    return out


# =========================================================
#  Geschlossene Drucker  (P1S / P2S teilen sich das Gehaeuse)
# =========================================================
def _gehaeuse(modell, dunkel):
    """Kasten in Dreiviertelansicht: Front mit Sichtfenster, rechte
       Seitenwand mit Logo, schmale Deckflaeche."""
    im, d = _neu(1240, 1200)

    korp   = KOHLE   if dunkel else STAHL
    korp_m = KOHLE_M if dunkel else STAHL_M
    korp_d = KOHLE_D if dunkel else STAHL_D
    schrift = (222, 224, 228) if dunkel else (54, 56, 60)

    FX0, FY0, FX1, FY1 = 56, 176, 742, 1104     # Front
    DX, DY = 392, 62                            # Tiefenversatz

    # --- Seitenwand ---
    _poly(d, [(FX1, FY0), (FX1 + DX, FY0 - DY), (FX1 + DX, FY1 - DY),
              (FX1, FY1)], fill=korp_m)
    _poly(d, [(FX1, FY0), (FX1 + DX, FY0 - DY), (FX1 + DX, FY0 - DY + 26),
              (FX1, FY0 + 26)], fill=korp)                  # Lichtkante oben
    _poly(d, [(FX1 + DX - 30, FY0 - DY), (FX1 + DX, FY0 - DY),
              (FX1 + DX, FY1 - DY), (FX1 + DX - 30, FY1 - DY)], fill=korp_d)

    # --- Deckflaeche ---
    _poly(d, [(FX0, FY0), (FX0 + DX, FY0 - DY), (FX1 + DX, FY0 - DY),
              (FX1, FY0)], fill=GLAS_M if dunkel else korp)
    if dunkel:                                              # Glasdeckel P1S
        _poly(d, [(FX0 + 34, FY0 - 14), (FX0 + DX - 22, FY0 - DY + 12),
                  (FX1 + DX - 34, FY0 - DY + 12), (FX1 - 26, FY0 - 14)],
              fill=(74, 78, 84))
        _poly(d, [(FX0 + 96, FY0 - 22), (FX0 + DX + 40, FY0 - DY + 6),
                  (FX0 + DX + 176, FY0 - DY + 6), (FX0 + 244, FY0 - 22)],
              fill=(118, 123, 130))
    # Filamentdurchlass auf dem Deckel
    _ell(d, (FX0 + DX + 152, FY0 - DY + 4, FX0 + DX + 232, FY0 - DY + 34),
         fill=korp_d)
    _ell(d, (FX0 + DX + 160, FY0 - DY + 8, FX0 + DX + 224, FY0 - DY + 30),
         fill=TIEF)

    # --- Front ---
    _rr(d, (FX0, FY0, FX1, FY1), 20, fill=korp)
    _rr(d, (FX0 + 10, FY0 + 8, FX1 - 10, FY0 + 22), 7, fill=korp_m)

    # Sichtfenster
    _rr(d, (96, 320, 702, 1006), 10, fill=GLAS)
    _rr(d, (96, 320, 702, 1006), 10, outline=TIEF, w=3)

    # ---- Innenleben hinter dem Glas ----
    _rr(d, (120, 366, 682, 404), 6, fill=(64, 67, 72))      # X-Achse
    _ln(d, [(126, 396), (676, 396)], (90, 94, 100), 3)
    _rr(d, (134, 400, 160, 972), 4, fill=(72, 76, 82))      # Z-Spindel
    for y in range(412, 964, 22):
        _ln(d, [(136, y), (158, y + 8)], (52, 55, 60), 3)
    _kreis(d, 566, 452, 62, fill=(70, 74, 80))              # Kammerluefter
    _kreis(d, 566, 452, 48, fill=(50, 53, 58))
    for k in range(7):
        a = math.radians(k * 51.4 + 12)
        _ln(d, [(566 + math.cos(a) * 16, 452 + math.sin(a) * 16),
                (566 + math.cos(a) * 44, 452 + math.sin(a) * 44)],
            (84, 88, 94), 4)
    _rr(d, (330, 396, 452, 512), 10, fill=(76, 80, 86))     # Druckkopf
    _rr(d, (344, 486, 438, 512), 5, fill=(56, 59, 64))
    _poly(d, [(382, 512), (400, 512), (396, 532), (386, 532)], fill=(44, 46, 50))
    _rr(d, (150, 742, 668, 772), 5, fill=BETT)              # Bett
    _rr(d, (150, 742, 668, 752), 4, fill=(78, 80, 84))
    _rr(d, (166, 772, 652, 800), 4, fill=(50, 52, 56))      # Bettrahmen
    _txt(d, (409, 786), "BUILD VOLUME  256 × 256 × 256 mm³", "semi", 17,
         (150, 154, 160))
    _rr(d, (214, 800, 604, 812), 3, fill=(46, 48, 52))
    # Glanz auf der Scheibe
    lay, ld = _neu(1240, 1200)
    _poly(ld, [(150, 320), (330, 320), (188, 1006), (96, 1006)],
          fill=(255, 255, 255, 16))
    _poly(ld, [(392, 320), (446, 320), (304, 1006), (250, 1006)],
          fill=(255, 255, 255, 10))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)

    # Tuergriff
    _rr(d, (664, 630, 754, 682), 26, fill=(226, 227, 230))
    _txt(d, (709, 656), "Bambu Lab", "semi", 15, (70, 72, 76))

    # Modellschriftzug oben rechts auf der Front
    _txt(d, (516, 236), "Bambu", "semi", 20, schrift, anchor="lm")
    _txt(d, (516, 260), "Lab", "semi", 20, schrift, anchor="lm")
    _txt(d, (690, 248), modell, "black", 54, schrift, anchor="rm", track=5)

    # Sockelleiste
    _rr(d, (FX0 + 6, FY1 - 66, FX1 - 6, FY1 - 12), 12, fill=korp_m)
    _rr(d, (FX0 + 44, FY1 - 44, FX0 + 200, FY1 - 30), 6, fill=korp_d)

    # --- Logo auf der Seitenwand (mitgeschert) ---
    mark = B.brick(230, color=(30, 31, 34) if not dunkel else (206, 208, 212))
    wort = B.wordmark(250, color=(30, 31, 34) if not dunkel else (206, 208, 212))
    blk = Image.new("RGBA", (max(mark.width, wort.width) + 8,
                             mark.height + wort.height + 30), (0, 0, 0, 0))
    blk.alpha_composite(mark, ((blk.width - mark.width) // 2, 0))
    blk.alpha_composite(wort, ((blk.width - wort.width) // 2,
                               mark.height + 30))
    blk = _schere(blk, -DY / DX)
    im.alpha_composite(blk, (int((FX1 + 150) * SS - blk.width / 2),
                             int(520 * SS - blk.height / 2)))
    return im, (FX0, FY0, FX1, FY1)


def p2s(breite=700):
    """P2S: helles Metallgehaeuse, grosser Touchscreen oben links."""
    key = ("p2s", int(breite))
    if key in _cache:
        return _cache[key]
    im, box = _gehaeuse("P2S", dunkel=False)
    d = ImageDraw.Draw(im)

    # Touchscreen sitzt am Ausleger und ueberlappt die Frontkante -
    # freischwebend wuerde er wie ein zweites Geraet wirken.
    _rr(d, (196, 236, 340, 302), 14, fill=STAHL_D)          # Ausleger
    _rr(d, (46, 62, 370, 288), 20, fill=(40, 42, 46))
    _rr(d, (60, 76, 356, 274), 12, fill=(24, 26, 30))
    _rr(d, (68, 84, 108, 266), 8, fill=(46, 49, 54))        # Seitenleiste
    for i, col in enumerate([(214, 216, 220), (120, 190, 130),
                             (170, 172, 178), (170, 172, 178)]):
        _kreis(d, 88, 104 + i * 42, 8, fill=col)
    for r in range(4):                                      # Kacheln
        y = 88 + r * 46
        _rr(d, (118, y, 228, y + 38), 6, fill=(44, 47, 52))
        _rr(d, (128, y + 8, 184, y + 15), 3, fill=(126, 130, 136))
        _rr(d, (128, y + 21, 210, y + 29), 3, fill=(198, 202, 208))
    _rr(d, (238, 88, 348, 212), 6, fill=(38, 41, 46))       # Vorschaubild
    _poly(d, [(258, 188), (330, 188), (316, 158), (272, 158)],
          fill=(120, 124, 130))
    _rr(d, (238, 222, 348, 260), 6, fill=(44, 47, 52))
    _rr(d, (248, 234, 302, 244), 3, fill=(126, 130, 136))
    _rr(d, (310, 230, 340, 250), 9, fill=GRUEN)
    _kreis(d, 333, 240, 7, fill=WEISS)

    out = _fertig(im, breite)
    _cache[key] = out
    return out


def p1s(breite=700):
    """P1S: dunkles Gehaeuse, Glasdeckel, kleines Display unten rechts."""
    key = ("p1s", int(breite))
    if key in _cache:
        return _cache[key]
    im, box = _gehaeuse("P1S", dunkel=True)
    d = ImageDraw.Draw(im)

    # kleines Display mit Drehknopf, unten rechts auf der Front
    _rr(d, (548, 1026, 664, 1090), 8, fill=(30, 32, 36))
    _rr(d, (558, 1036, 654, 1080), 4, fill=(52, 58, 54))
    _rr(d, (566, 1044, 620, 1052), 2, fill=(150, 190, 158))
    _rr(d, (566, 1060, 600, 1068), 2, fill=(110, 140, 116))
    _kreis(d, 700, 1058, 26, fill=KOHLE_D)
    _kreis(d, 700, 1058, 18, fill=(102, 104, 109))
    _kreis(d, 700, 1050, 5, fill=(38, 40, 44))

    out = _fertig(im, breite)
    _cache[key] = out
    return out


# =========================================================
#  AMS lite  -  Frontansicht (nach dem Herstellerfoto von vorn)
# =========================================================
# Von vorn zeigt das AMS lite oben die vier nummerierten Vorschub-
# trommeln, in der Mitte die beiden Rollenhalter-Fluegel, dahinter die
# Saeule und unten den gespreizten Fuss. Die Kreuzansicht davor war aus
# der Schraegaufnahme abgeleitet und stimmte so nicht.
# Gezeichnet wird auf 900 Einheiten Breite, ausgeliefert wird nur der
# Ausschnitt mit dem Geraet - sonst frisst leerer Rand die halbe
# Bildbreite und das AMS lite wirkt neben dem Pro winzig.
LITE_ROH = 900
LITE_X0, LITE_W, LITE_H = 128, 644, 990
SLOT_LITE = [250, 362, 538, 650]        # Mitten der vier Trommeln
LITE_CY, LITE_KW, LITE_KH = 179, 112, 292
FILA = [(226, 228, 232), (74, 116, 194), (96, 168, 104), (206, 96, 74)]


def _lite_trommel(d, cx, nummer):
    """Eine Vorschubtrommel: dunkel oben, metallisch aufgehellt nach unten."""
    x0, x1 = cx - 52, cx + 52
    _rr(d, (x0, 46, x1, 312), 50, fill=KOHLE_M)
    _rr(d, (x0, 214, x1, 312), 46, fill=(128, 130, 135))       # heller Fuss
    _re(d, (x0, 214, x1, 250), fill=(106, 108, 113))
    _ell(d, (x0, 46, x1, 96), fill=(106, 108, 113))            # Deckel
    _ell(d, (x0 + 8, 52, x1 - 8, 90), fill=KOHLE_M)
    _txt(d, (cx, 71), str(nummer), "bold", 26, (190, 192, 198))
    _rr(d, (x0 + 8, 124, x0 + 20, 196), 6, fill=(60, 62, 66))  # Fuge


def _lite_fluegel(d, x_aussen, x_innen):
    """Ein Rollenhalter: Spindel mit eckigen Deckplatten, wie im Foto."""
    links = x_aussen < x_innen
    xa, xb = (x_aussen, x_innen) if links else (x_innen, x_aussen)
    _rr(d, (xa + 10, 538, xb, 628), 8, fill=(88, 90, 95))      # offene Mechanik
    _rr(d, (xa + 2, 552, xb, 614), 31, fill=HELL)              # Spindel
    _rr(d, (xa + 12, 556, xb - 10, 572), 8, fill=(240, 240, 243))
    ecke = xa if links else xb
    spitz = 46 if links else -46
    for y0, y1, yk in ((491, 546, 522), (674, 620, 644)):      # Deckplatten
        _poly(d, [(x_innen, y0), (ecke + spitz, y0), (ecke, yk),
                  (ecke, y1), (x_innen, y1)], fill=HELL_M)
    for y in (500, 658):                                       # Riegel
        for k in range(2):
            bx = ecke + spitz * (1.7 + k * 2.0)
            _rr(d, (min(bx, bx + 44), y, max(bx, bx + 44), y + 15), 4,
                fill=(122, 124, 130))
    _ell(d, (ecke - 6, 552, ecke + 38, 614), fill=HELL_M)      # Spindelkappe


def ams_lite(breite=420):
    key = ("lite", int(breite))
    if key in _cache:
        return _cache[key]
    im, d = _neu(LITE_ROH, LITE_H)

    for cx, nr in zip(SLOT_LITE, (1, 2, 3, 4)):
        _lite_trommel(d, cx, nr)

    # --- Saeule: steht vor den Trommeln, wie im Foto ---
    _rr(d, (368, 52, 532, 764), 74, fill=HELL)
    _rr(d, (384, 64, 424, 740), 20, fill=(240, 240, 243))      # Lichtkante
    _rr(d, (502, 64, 520, 740), 9, fill=HELL_D)
    _rr(d, (392, 44, 508, 158), 52, fill=HELL_M)               # Kopfkappe
    _ell(d, (412, 50, 488, 88), fill=(242, 242, 245))
    _kreis(d, 450, 240, 7, fill=HELL_DD)

    # --- Vorschubgriffe mit gelbem Knopf, ganz vorn ---
    for cx in (352, 548):
        _rr(d, (cx - 18, 172, cx + 18, 218), 9, fill=(52, 54, 58))
        _kreis(d, cx, 184, 13, fill=GOLD)
        _rr(d, (cx - 54, 206, cx + 54, 334), 18, fill=(100, 102, 107))
        _rr(d, (cx - 54, 206, cx + 54, 248), 16, fill=(74, 76, 81))
        _kreis(d, cx - 2, 288, 42, fill=(232, 180, 44))        # gelber Knopf
        _kreis(d, cx - 2, 288, 42, outline=(194, 146, 28), w=4)
        _kreis(d, cx - 12, 276, 13, fill=(246, 214, 118))

    # Die Fluegel enden an der Saeule, dazwischen bleibt sie sichtbar.
    _lite_fluegel(d, 152, 374)
    _lite_fluegel(d, 748, 526)

    # --- Fuss: schmaler Hals, konkav gespreizte Standflaeche.
    #     Der Hals muss oben mindestens so breit sein wie die Saeule,
    #     sonst lugt sie unten seitlich heraus. ---
    _poly(d, [(370, 716), (530, 716), (548, 928), (352, 928)], fill=KOHLE_M)
    _poly(d, [(370, 716), (416, 716), (410, 928), (352, 928)],
          fill=(84, 86, 91))
    links = [(352, 918)] + [(352 - 194 * (i / 12) ** 1.9,
                             918 + 74 * (i / 12) ** 0.62) for i in range(1, 13)]
    rechts = [(900 - x, y) for x, y in reversed(links)]
    _poly(d, links + rechts + [(706, 1000), (194, 1000)], fill=KOHLE_D)
    _rr(d, (150, 962, 750, 1002), 18, fill=KOHLE_M)
    _rr(d, (150, 962, 750, 976), 8, fill=(112, 114, 119))

    im = im.crop((LITE_X0 * SS, 0, (LITE_X0 + LITE_W) * SS, LITE_H * SS))
    out = _fertig(im, breite)
    _cache[key] = out
    return out


# =========================================================
#  AMS 2 Pro  -  Frontansicht (nach dem Herstellerfoto von vorn)
# =========================================================
# Von vorn stehen die vier Rollen hochkant: sichtbar ist die Wicklung
# als senkrechtes Faserband, nicht die runde Flanke. Darueber die
# getoente Haube, darunter das Rauchglas mit den vier Vorschueben.
PRO_W, PRO_H = 1400, 830
SLOT_PRO = [233, 525, 825, 1131]        # Mitten der vier Faserbaender
PRO_CY, PRO_KW, PRO_KH = 214, 244, 356
BAND_W = 221


def ams2_pro(breite=530, hitze=False):
    key = ("pro", int(breite), bool(hitze))
    if key in _cache:
        return _cache[key]
    im, d = _neu(PRO_W, PRO_H)

    # --- Innenraum: Trennwaende und die vier Filamentbaender ---
    _rr(d, (60, 20, 1340, 770), 10, fill=(204, 206, 210))
    for x in SLOT_PRO:
        _rr(d, (x - BAND_W / 2 - 36, 20, x + BAND_W / 2 + 36, 770), 6,
            fill=(230, 231, 235))
    for x, col in zip(SLOT_PRO, FILA):
        x0, x1 = x - BAND_W / 2, x + BAND_W / 2
        _re(d, (x0, 46, x1, 770), fill=col)
        dunkel = tuple(int(v * 0.72) for v in col)
        for k in range(int(BAND_W / 7) + 1):                   # Einzelfasern
            fx = x0 + 3 + k * 7
            _ln(d, [(fx, 50), (fx, 766)], dunkel, 3)
        _re(d, (x0, 46, x1, 60), fill=tuple(int(v * 0.9) for v in col))

    # --- Haube: getoentes Milchglas ueber dem oberen Teil ---
    lay, ld = _neu(PRO_W, PRO_H)
    _rr(ld, (28, 6, 1372, 470), 44, fill=(166, 170, 176, 92))
    _rr(ld, (28, 6, 1372, 302), 44, fill=(198, 202, 208, 76))  # oben milchiger
    _rr(ld, (28, 6, 1372, 470), 44, outline=(138, 142, 148, 190), w=6)
    for x in (88, 1312):                                       # Kantenglanz
        _rr(ld, (x - 11, 46, x + 11, 436), 11, fill=(255, 255, 255, 62))
    maske = Image.new("L", lay.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle(
        [28 * SS, 6 * SS, 1372 * SS, 470 * SS], radius=44 * SS, fill=255)
    lay.putalpha(ImageChops.multiply(lay.getchannel("A"), maske))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    _ell(d, (628, 338, 716, 388), fill=(144, 146, 151))        # Deckelknopf
    _ell(d, (636, 342, 708, 380), fill=(184, 186, 191))

    # --- Sichtfenster: Rauchglas ueber dem unteren Innenraum ---
    lay, ld = _neu(PRO_W, PRO_H)
    _rr(ld, (89, 400, 1304, 772), 8, fill=(22, 23, 26, 233))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)

    # --- Vorschuebe hinter dem Glas: dunkle Rauchgehaeuse, in denen die
    #     Zahnraeder warm durchschimmern - nicht als helle Kaesten. ---
    for x in SLOT_PRO:
        _rr(d, (x - 30, 408, x + 30, 436), 8, fill=(82, 85, 90))
        _rr(d, (x - 66, 424, x + 66, 514), 13, fill=(46, 42, 34))
        _rr(d, (x - 58, 432, x + 58, 506), 9, fill=(78, 62, 32))
        for k in range(4):                                     # Zahnraeder
            _kreis(d, x - 42 + k * 28, 470, 12, fill=(172, 126, 42))
            _kreis(d, x - 42 + k * 28, 470, 5, fill=(58, 46, 24))
        _rr(d, (x - 66, 514, x + 66, 590), 13, fill=(48, 43, 34))
        _rr(d, (x - 56, 522, x + 56, 582), 9, fill=(96, 74, 34))
        _rr(d, (x - 30, 530, x + 30, 574), 6, fill=(150, 108, 38))
        _rr(d, (x - 68, 596, x + 68, 748), 16, fill=(96, 98, 103))
        _rr(d, (x - 68, 596, x + 68, 622), 10, fill=(124, 126, 131))
        if hitze:
            _rr(d, (x - 46, 700, x + 46, 716), 6, fill=WARM)
    _rr(d, (110, 528, 1284, 572), 8, fill=(28, 29, 32))        # Querschiene
    for x in (374, 676, 978):                                  # Trennfinnen
        _poly(d, [(x, 424), (x + 16, 470), (x + 16, 556), (x - 16, 556),
                  (x - 16, 470)], fill=(30, 31, 34))
    _kreis(d, 672, 515, 20, fill=(20, 21, 24))
    _kreis(d, 672, 515, 12, fill=(44, 46, 50))

    # --- Beheizt: warmer Schein in der Kammer ---
    if hitze:
        lay, ld = _neu(PRO_W, PRO_H)
        _rr(ld, (96, 150, 1304, 440), 90, fill=WARM + (74,))
        lay = lay.filter(ImageFilter.GaussianBlur(30 * SS))
        maske = Image.new("L", lay.size, 0)
        ImageDraw.Draw(maske).rounded_rectangle(
            [28 * SS, 6 * SS, 1372 * SS, 470 * SS], radius=44 * SS, fill=255)
        lay.putalpha(ImageChops.multiply(lay.getchannel("A"), maske))
        im.alpha_composite(lay)
        d = ImageDraw.Draw(im)

    # --- Gehaeuse rundherum ---
    _rr(d, (0, 368, PRO_W, 412), 10, fill=KOHLE_D)
    _re(d, (0, 400, 92, 792), fill=(40, 42, 46))
    _re(d, (1301, 400, PRO_W, 792), fill=(40, 42, 46))
    _re(d, (0, 764, PRO_W, 792), fill=(40, 42, 46))
    _rr(d, (12, 774, 1388, 822), 16, fill=(52, 54, 58))
    _rr(d, (12, 774, 1388, 788), 8, fill=(74, 76, 81))

    # Schriftzug auf der Frontscheibe. Sitzt in der dunklen Luecke
    # zwischen Vorschub 3 und 4 - ueber dem hellen Zahnradkasten waere
    # weisse Schrift kaum lesbar.
    _txt(d, (1002, 418), "Bambu Lab", "semi", 20, (198, 200, 206), track=1)
    _txt(d, (1002, 462), "AMS 2", "black", 48, (240, 242, 246), track=7)
    _rr(d, (1114, 442, 1178, 482), 8, fill=(214, 216, 220))
    _txt(d, (1146, 462), "PRO", "black", 22, (36, 38, 42), track=2)

    out = _fertig(im, breite)
    _cache[key] = out
    return out


def slots_lite(cx, cy, breite):
    """Leuchtkapseln der vier Rollenplaetze, wenn das AMS lite mit dieser
       Breite auf (cx, cy) sitzt."""
    f = breite / LITE_W
    x0, y0 = cx - breite / 2, cy - breite * LITE_H / LITE_W / 2
    return [(x0 + (sx - LITE_X0) * f, y0 + LITE_CY * f, LITE_KW * f,
             LITE_KH * f, LITE_KW * f / 2) for sx in SLOT_LITE]


def slots_pro(cx, cy, breite):
    """Dasselbe fuer den AMS 2 Pro."""
    f = breite / PRO_W
    x0, y0 = cx - breite / 2, cy - breite * PRO_H / PRO_W / 2
    return [(x0 + sx * f, y0 + PRO_CY * f, PRO_KW * f, PRO_KH * f, 26 * f)
            for sx in SLOT_PRO]


# =========================================================
#  Bauraum als Platte in Schraegansicht
# =========================================================
def bauraum(breite=620, mm=180, vergleich=None, name=None):
    """Druckflaeche mit Massangaben. vergleich = kleinere Flaeche
       zusaetzlich gestrichelt hineinlegen (zeigt den Unterschied)."""
    key = ("raum", int(breite), mm, vergleich, name)
    if key in _cache:
        return _cache[key]
    im, d = _neu(900, 620)
    CX, CY, A, Bv, TH = 450, 286, 336, 168, 30

    def raute(f):
        return [(CX, CY - Bv * f), (CX + A * f, CY),
                (CX, CY + Bv * f), (CX - A * f, CY)]

    p = raute(1.0)
    _poly(d, [p[3], p[2], (p[2][0], p[2][1] + TH), (p[3][0], p[3][1] + TH)],
          fill=(38, 39, 42))                                  # Kante links
    _poly(d, [p[2], p[1], (p[1][0], p[1][1] + TH), (p[2][0], p[2][1] + TH)],
          fill=(48, 49, 52))                                  # Kante rechts
    _poly(d, p, fill=BETT)
    _poly(d, p, outline=(96, 98, 102), w=3)
    for i in range(1, 8):                                     # Raster
        t = i / 8
        _ln(d, [(p[3][0] + (p[0][0] - p[3][0]) * t,
                 p[3][1] + (p[0][1] - p[3][1]) * t),
                (p[2][0] + (p[1][0] - p[2][0]) * t,
                 p[2][1] + (p[1][1] - p[2][1]) * t)], (76, 78, 82), 2)
        _ln(d, [(p[3][0] + (p[2][0] - p[3][0]) * t,
                 p[3][1] + (p[2][1] - p[3][1]) * t),
                (p[0][0] + (p[1][0] - p[0][0]) * t,
                 p[0][1] + (p[1][1] - p[0][1]) * t)], (76, 78, 82), 2)

    if vergleich:
        f = vergleich / mm
        q = raute(f)
        for i in range(4):
            P.dashed_line(d, (q[i][0] * SS, q[i][1] * SS),
                          (q[(i + 1) % 4][0] * SS, q[(i + 1) % 4][1] * SS),
                          14 * SS, 11 * SS, 3 * SS, (198, 200, 206, 255))
        _txt(d, (CX, CY - 6), f"{vergleich}", "black", 48, (206, 208, 214))
        _txt(d, (CX, CY + 34), "A1 mini", "semi", 26, (182, 184, 190))

    # Masslinien an den beiden vorderen Kanten
    for a, b, lx, ly, rot in ((p[3], p[2], -62, 34, False),
                              (p[2], p[1], 62, 34, True)):
        ax, ay = a[0] + (0 if rot else -18), a[1] + 46
        bx, by = b[0] + (18 if rot else 0), b[1] + 46
        _ln(d, [(ax, ay), (bx, by)], (108, 110, 116), 3)
        for px, py in ((ax, ay), (bx, by)):
            _ln(d, [(px, py - 10), (px, py + 10)], (108, 110, 116), 3)
        _txt(d, ((ax + bx) / 2 + (30 if rot else -30), (ay + by) / 2 + 30),
             f"{mm} mm", "black", 40, (52, 54, 58))

    if name:
        _txt(d, (CX, 42), name, "semi", 36, (98, 100, 106), track=1)

    out = _fertig(im, breite)
    _cache[key] = out
    return out


# =========================================================
#  Kamera-Ansicht aus dem Drucker  (animiert)
# =========================================================
def kamera_pov(breite, t, dur):
    """Was die eingebaute Kamera sieht: Bett, laufender Druck, Overlay."""
    im, d = _neu(900, 640)
    p = max(0.0, min(1.0, t / max(dur, 0.01)))

    _rr(d, (0, 0, 900, 640), 26, fill=(22, 23, 26))

    # Kammerlicht
    lay, ld = _neu(900, 640)
    _ell(ld, (110, -140, 790, 470), fill=(255, 226, 180, 34))
    lay = lay.filter(ImageFilter.GaussianBlur(30 * SS))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)

    # Bett in Schraegansicht
    bett = [(450, 300), (816, 404), (450, 520), (84, 404)]
    _poly(d, [bett[3], bett[2], (bett[2][0], bett[2][1] + 24),
              (bett[3][0], bett[3][1] + 24)], fill=(30, 31, 34))
    _poly(d, [bett[2], bett[1], (bett[1][0], bett[1][1] + 24),
              (bett[2][0], bett[2][1] + 24)], fill=(38, 39, 42))
    _poly(d, bett, fill=(56, 58, 62))
    for i in range(1, 7):
        t2 = i / 7
        _ln(d, [(bett[3][0] + (bett[0][0] - bett[3][0]) * t2,
                 bett[3][1] + (bett[0][1] - bett[3][1]) * t2),
                (bett[2][0] + (bett[1][0] - bett[2][0]) * t2,
                 bett[2][1] + (bett[1][1] - bett[2][1]) * t2)],
            (72, 74, 78), 2)

    # gedrucktes Teil, waechst waehrend der Szene
    h = 46 + 78 * p
    _poly(d, [(374, 372 - h), (526, 372 - h), (526, 372), (374, 372)],
          fill=(122, 126, 132))
    _poly(d, [(374, 372 - h), (450, 344 - h), (602, 344 - h), (526, 372 - h)],
          fill=(158, 162, 168))
    _poly(d, [(526, 372 - h), (602, 344 - h), (602, 344), (526, 372)],
          fill=(96, 99, 104))
    for k in range(int(h / 9)):
        y = 372 - k * 9
        _ln(d, [(376, y), (524, y)], (104, 108, 114), 2)

    # Druckkopf, faehrt hin und her
    kx = 450 + math.sin(t * 2.1) * 132
    _rr(d, (kx - 54, 178, kx + 54, 262), 10, fill=(74, 78, 84))
    _rr(d, (kx - 40, 248, kx + 40, 266), 5, fill=(52, 55, 60))
    _poly(d, [(kx - 9, 266), (kx + 9, 266), (kx + 5, 286), (kx - 5, 286)],
          fill=(40, 42, 46))
    _kreis(d, kx + 2, 302 - h * 0.0, 5, fill=WARM)

    # --- Overlay ---
    for cx, cy, sx, sy in ((46, 46, 1, 1), (854, 46, -1, 1),
                           (46, 594, 1, -1), (854, 594, -1, -1)):
        _ln(d, [(cx, cy), (cx + 46 * sx, cy)], (214, 216, 220, 190), 4)
        _ln(d, [(cx, cy), (cx, cy + 38 * sy)], (214, 216, 220, 190), 4)
    blink = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 6.0))
    _kreis(d, 96, 92, 14, fill=ROT[:3] + (int(255 * blink),))
    _txt(d, (124, 92), "LIVE", "black", 30, (236, 238, 242), anchor="lm",
         track=3)
    _txt(d, (806, 92), "CAM 01", "semi", 24, (176, 180, 186), anchor="rm",
         track=2)
    _rr(d, (96, 540, 372, 580), 14, fill=(18, 19, 22, 190))
    _txt(d, (118, 560), "Druck läuft · 68 %", "semi", 24, (222, 224, 228),
         anchor="lm")

    # Vignette
    lay, ld = _neu(900, 640)
    _rr(ld, (-70, -70, 970, 710), 90, outline=(0, 0, 0, 150), w=110)
    lay = lay.filter(ImageFilter.GaussianBlur(26 * SS))
    im.alpha_composite(lay)

    maske = Image.new("L", im.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle([0, 0, im.width - 1, im.height - 1],
                                            radius=26 * SS, fill=255)
    im.putalpha(maske)
    return _fertig(im, breite)


# =========================================================
#  Testbilder
# =========================================================
if __name__ == "__main__":
    import os
    ziel = os.environ.get("TTV_TEST", ".")
    a1_mini(640).save(f"{ziel}/t_a1.png")
    p1s(700).save(f"{ziel}/t_p1s.png")
    p2s(700).save(f"{ziel}/t_p2s.png")
    ams_lite(520).save(f"{ziel}/t_lite.png")
    ams2_pro(600, hitze=True).save(f"{ziel}/t_pro.png")
    bauraum(620, 180, name="A1 mini").save(f"{ziel}/t_raum180.png")
    bauraum(620, 256, vergleich=180, name="P1S · P2S").save(f"{ziel}/t_raum256.png")
    kamera_pov(700, 2.0, 4.0).save(f"{ziel}/t_cam.png")
    print("Testbilder in", ziel)
