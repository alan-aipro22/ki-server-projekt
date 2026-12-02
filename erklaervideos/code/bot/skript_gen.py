"""Phase 3: Thema -> Video-JSON für scripts/video.py, per lokalem LLM (Ollama).

Das Modell schreibt nur Text. Struktur, Dauer, Name und CTA setzt der Code.
Jede Zahl im Skript wird automatisch in eine Prüfliste übernommen, denn kleine
Modelle erfinden Normwerte, die überzeugend klingen und falsch sind.

Test ohne Bot:   python skript_gen.py "Passungen H7/g6"
"""
import datetime
import json
import os
import re
import sys
import unicodedata

import requests

import pipeline as P


def _e(name, default=""):
    return os.environ.get(name, default)


# ------------------------------------------------------------------ Schema
# Ollama erzwingt dieses Schema beim Erzeugen. Das ist für kleine Modelle der
# wichtigste Schutz gegen kaputtes JSON.

def _s(maxlen=None):
    d = {"type": "string"}
    if maxlen:
        d["maxLength"] = maxlen
    return d


SCHEMA = {
    "type": "object",
    "required": ["hook", "blocks", "cta_comment", "caption", "hashtags", "pruefen"],
    "properties": {
        "hook": {
            "type": "object", "required": ["kopf", "hero", "bar"],
            "properties": {"kopf": _s(26), "hero": _s(26), "bar": _s(36)}},
        "blocks": {
            "type": "array", "minItems": 3, "maxItems": 5,
            "items": {
                "type": "object",
                "required": ["befehl", "kopf", "hero", "rows", "faz", "faz2", "karte"],
                "properties": {
                    "befehl": _s(14), "kopf": _s(28), "hero": _s(16),
                    "rows": {"type": "array", "maxItems": 4, "items": {
                        "type": "object", "required": ["label", "wert"],
                        "properties": {"label": _s(28), "wert": _s(14)}}},
                    "faz": _s(28), "faz2": _s(18), "karte": _s(16)}}},
        "cta_comment": {
            "type": "object", "required": ["wort", "faz", "faz2"],
            "properties": {"wort": _s(10), "faz": _s(24), "faz2": _s(20)}},
        "caption": _s(400),
        "hashtags": {"type": "array", "minItems": 3, "maxItems": 6, "items": _s(30)},
        "pruefen": {"type": "array", "maxItems": 12, "items": {
            "type": "object", "required": ["aussage", "quelle"],
            "properties": {"aussage": _s(160), "quelle": _s(80)}}},
    },
}

SYSTEM = """Du schreibst Skripte für kurze, stumme Erklärvideos (Instagram Reels) im Bereich {thema}.
Zielgruppe: Auszubildende und Einsteiger. Sprache: Deutsch, Fachbegriffe wie üblich.
Das Video besteht aus einem Hook und 3 bis 5 Tipp-Blöcken, jeder Block zeigt EIN Fachthema.

Aufbau pro Block (alle Texte sehr kurz, sie stehen gross im Bild):
- befehl: ein Wort in Kleinbuchstaben ohne Umlaute, Schlagwort des Blocks
- kopf: kurze Zeile über dem Hero-Wort, z. B. "wähle für die Welle"
- hero: das grosse Wort oder die Zahl, z. B. ein Kennwert
- rows: 0 bis 4 Zeilen für eine Datenkarte, je label und wert (Wert höchstens 14 Zeichen)
- faz + faz2: Nutzen in zwei Teilen, faz2 ist das grosse Schlusswort

Regeln, bitte genau beachten:
1. Keine Einzelursache-Behauptungen. Verboten sind Sätze wie "liegt nie an", "liegt nur an",
   "die einzige Ursache". Ein Hebel darf der grösste sein, schliesst andere aber nie aus.
2. Zahlen und Werte sind Startwerte, kein Gesetz. Schreibe "guter Startwert" statt "der richtige Wert",
   wo es zum Thema passt. Nenne nur Werte, die du sicher aus gängigen Normen oder Lehrbüchern kennst.
   Wenn du unsicher bist, lass die Zahl weg und formuliere ohne Zahl.
3. faz und faz2 müssen sachlich stimmen. Kürze nie auf Kosten der Richtigkeit.
4. Keine Kraftwörter, kein Marketing, keine Übertreibungen.
5. Liste in "pruefen" JEDE Aussage mit einer Zahl, Norm oder einem Grenzwert auf, mit einem
   Vorschlag, wo man sie nachschlägt (z. B. "Tabellenbuch Metall", "DIN 7157", "Herstellerdatenblatt").
6. caption: 2 bis 3 kurze Sätze für Instagram, die letzte Zeile ist eine Frage an die Zuschauer.
   hashtags: 3 bis 6, ohne #-Zeichen.
7. cta_comment.wort: ein einzelnes Wort in Grossbuchstaben, zu dem die Zuschauer kommentieren sollen.

Antworte ausschliesslich mit JSON nach dem vorgegebenen Schema."""

# Satzmuster, die nach Lektion 3 in LEKTIONEN.md nicht erlaubt sind
VERBOTEN = [
    r"liegt\s+(nie|nicht|niemals|nur|allein)\b",
    r"\beinzig\w*",
    r"\bniemals\b",
    r"\bnie\s+an\b",
]


# --------------------------------------------------------------------- LLM

def _llm(thema, korrektur):
    url = _e("LLM_URL", "http://localhost:11434").rstrip("/") + "/api/chat"
    nutzer = f"Thema: {thema}"
    if korrektur:
        nutzer += ("\n\nDein letzter Entwurf hatte Probleme, bitte beheben:\n- "
                   + "\n- ".join(korrektur))
    body = {
        "model": _e("LLM_MODEL", "qwen3:4b"),
        "stream": False,
        "format": SCHEMA,
        "think": False,
        "keep_alive": _e("LLM_KEEP_ALIVE", "0"),   # "0": RAM sofort wieder freigeben
        "options": {"temperature": 0.5, "num_ctx": 4096},
        "messages": [
            {"role": "system", "content": SYSTEM.format(
                thema=_e("KANAL_THEMA", "Maschinenbau"))},
            {"role": "user", "content": nutzer + "\n/no_think"},
        ],
    }
    r = requests.post(url, json=body, timeout=int(_e("LLM_TIMEOUT", "7200")))
    r.raise_for_status()
    text = r.json()["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


# --------------------------------------------------------------- Aufbereiten

def _slug(text, n=30):
    t = unicodedata.normalize("NFKD", text.lower().replace("ß", "ss"))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:n] or "video"


def _befehl(text):
    return _slug(text, 14)


def _alle_texte(video):
    h = video["hook"]
    yield "Hook", h["kopf"]
    yield "Hook", h["hero"]
    for b in video["blocks"]:
        n = b["nummer"]
        for k in ("kopf", "hero", "faz", "faz2"):
            yield f"Block {n}", b[k]
        for lab, wert in (b.get("rows") or []):
            yield f"Block {n}", f"{lab}: {wert}"


def zahlenliste(video):
    """Alles mit Ziffern, damit nichts ungeprüft durchrutscht."""
    gesehen, out = set(), []
    for wo, t in _alle_texte(video):
        if re.search(r"\d", t) and (wo, t) not in gesehen:
            gesehen.add((wo, t))
            out.append(f"{wo} – {t}")
    return out


def _bauen(daten, thema):
    """LLM-Antwort -> (video-JSON, meta, probleme)."""
    probleme = []
    blocks = []
    for i, b in enumerate(daten["blocks"], 1):
        rows = [[r["label"].strip(), r["wert"].strip()] for r in b["rows"]
                if r["label"].strip() and r["wert"].strip()]
        blocks.append({
            "nummer": i,
            "befehl": _befehl(b["befehl"]),
            "kopf": b["kopf"].strip(),
            "hero": b["hero"].strip(),
            "rows": rows or None,
            "faz": b["faz"].strip(),
            "faz2": b["faz2"].strip(),
            "karte": b["karte"].strip() or "Daten",
        })
    cc = daten["cta_comment"]
    video = {
        "hook": {k: daten["hook"][k].strip() for k in ("kopf", "hero", "bar")},
        "blocks": blocks,
        "cta_comment": {"kopf": "Kommentier", "wort": cc["wort"].strip().upper(),
                        "faz": cc["faz"].strip(), "faz2": cc["faz2"].strip()},
        "cta_follow": {"handle": _e("CTA_HANDLE", "Maschinenbau Tipps"),
                       "faz": "neue Tipps",
                       "tage": _e("CTA_TAGE", "Di · Do · So"),
                       "zeit": _e("CTA_ZEIT", "19:30")},
    }

    volltext = " ".join(t for _, t in _alle_texte(video)).lower()
    for muster in VERBOTEN:
        m = re.search(muster, volltext)
        if m:
            probleme.append(f"Verbotene Formulierung \"{m.group(0)}\" "
                            "(keine Einzelursache-Behauptungen)")
    if not video["hook"]["hero"]:
        probleme.append("Hook-Hero ist leer")
    if len({b["hero"].lower() for b in blocks}) < len(blocks):
        probleme.append("Zwei Blöcke haben dasselbe Hero-Wort")
    for b in blocks:
        if not (b["kopf"] and b["hero"] and b["faz"] and b["faz2"]):
            probleme.append(f"Block {b['nummer']} hat ein leeres Textfeld")

    tags = " ".join("#" + re.sub(r"\W+", "", t) for t in daten["hashtags"]
                    if re.sub(r"\W+", "", t))
    meta = {
        "thema": thema,
        "caption": daten["caption"].strip() + "\n\n" + tags,
        "pruefen_llm": [f"{p['aussage']}  → {p['quelle']}" for p in daten["pruefen"]],
        "pruefen_zahlen": zahlenliste(video),
    }
    return video, meta, probleme


def _speichern(cfg, video, meta, thema):
    basis = f"mb_{_slug(thema)}_{datetime.date.today():%y%m%d}"
    name, k = basis, 2
    while os.path.exists(os.path.join(cfg["VIDEOS_DIR"], name)):
        name, k = f"{basis}_{k}", k + 1
    ordner = os.path.join(cfg["VIDEOS_DIR"], name)
    os.makedirs(ordner)
    video = {"name": name, "deko": "zahnrad", **video}
    pfad = os.path.join(ordner, f"{name}.json")
    with open(pfad, "w", encoding="utf-8") as f:
        json.dump(video, f, ensure_ascii=False, indent=2)
    with open(os.path.join(ordner, f"{name}.meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return name, pfad


def erzeuge(cfg, thema, fortschritt=lambda t: None):
    """Gibt (name, json_pfad, meta, vorschau_text) zurück."""
    korrektur = []
    for versuch in (1, 2):
        fortschritt(f"Schreibe Skript (Versuch {versuch} von 2) …")
        try:
            daten = json.loads(_llm(thema, korrektur))
            video, meta, probleme = _bauen(daten, thema)
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            video, meta, probleme = None, None, [f"Antwort unbrauchbar: {e!r}"]
        if not probleme:
            break
        korrektur = probleme
    else:
        raise RuntimeError("Kein brauchbares Skript nach 2 Versuchen:\n- "
                           + "\n- ".join(probleme))

    name, pfad = _speichern(cfg, video, meta, thema)
    try:                                   # Trockenlauf: kennt video.py das Format?
        P._video_py(cfg, pfad, "info")
    except RuntimeError as e:
        raise RuntimeError(f"video.py lehnt das Skript ab:\n{e}")
    return name, pfad, meta, vorschau(video, meta)


def vorschau(video, meta):
    z = ["📝 " + video["hook"]["kopf"].upper() + " – " + video["hook"]["hero"]]
    for b in video["blocks"]:
        z.append(f"{b['nummer']}. {b['kopf']} {b['hero'].upper()} → "
                 f"{b['faz']} {b['faz2']}")
    z.append(f"CTA: Kommentier {video['cta_comment']['wort']}")
    z.append("\n⚠️ Vor dem Rendern prüfen (Tabellenbuch, Norm, Datenblatt):")
    z += [f"• {x}" for x in meta["pruefen_zahlen"]] or ["• (keine Zahlen im Text)"]
    if meta["pruefen_llm"]:
        z.append("\nVorschläge des Modells:")
        z += [f"• {x}" for x in meta["pruefen_llm"]]
    z.append("\nCaption:\n" + meta["caption"])
    return "\n".join(z)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('Nutzung: python skript_gen.py "Thema"')
    here = os.path.dirname(os.path.abspath(__file__))
    proj = os.path.dirname(here)
    cfg = {"PY": sys.executable,
           "SCRIPTS_DIR": os.path.join(proj, "scripts"),
           "VIDEOS_DIR": os.path.join(proj, "videos"),
           "TTV_FONTDIR": _e("TTV_FONTDIR", os.path.join(proj, "fonts", "ttf")),
           "TTV_WORKDIR": _e("TTV_WORKDIR", os.path.join(proj, ".work")),
           "TTV_OUTDIR": _e("TTV_OUTDIR", os.path.join(proj, "out"))}
    n, p, m, text = erzeuge(cfg, " ".join(sys.argv[1:]), print)
    print(text)
    print("\nGespeichert:", p)
