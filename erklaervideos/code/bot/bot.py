"""Telegram-Bot: Videos anstossen, Status sehen, Ergebnis freigeben.

Start:  python bot.py           (Konfiguration aus bot.env oder Umgebung)
Nur Chats aus ALLOWED_CHAT_IDS dürfen etwas auslösen.
"""
import os
import sys
import threading
import time
import traceback

import requests

import jobs as J
import pipeline as P
import skript_gen as G

HIER = os.path.dirname(os.path.abspath(__file__))
PROJEKT = os.path.dirname(HIER)


def lade_env(pfad):
    if not os.path.isfile(pfad):
        return
    for zeile in open(pfad, encoding="utf-8"):
        zeile = zeile.strip()
        if zeile and not zeile.startswith("#") and "=" in zeile:
            k, v = zeile.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


lade_env(os.path.join(HIER, "bot.env"))

CFG = {
    "PY": os.environ.get("PY", sys.executable),
    "SCRIPTS_DIR": os.environ.get("SCRIPTS_DIR", os.path.join(PROJEKT, "scripts")),
    "VIDEOS_DIR": os.environ.get("VIDEOS_DIR", os.path.join(PROJEKT, "videos")),
    "TTV_FONTDIR": os.environ.get("TTV_FONTDIR", os.path.join(PROJEKT, "fonts", "ttf")),
    "TTV_WORKDIR": os.environ.get("TTV_WORKDIR", os.path.join(PROJEKT, ".work")),
    "TTV_OUTDIR": os.environ.get("TTV_OUTDIR", os.path.join(PROJEKT, "out")),
}
TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
ERLAUBT = {int(x) for x in os.environ.get("ALLOWED_CHAT_IDS", "").split(",")
           if x.strip()}
DB = os.environ.get("BOT_DB", os.path.join(HIER, "jobs.db"))

if not TOKEN:
    sys.exit("TELEGRAM_TOKEN fehlt (siehe bot/bot.env.example).")

API = f"https://api.telegram.org/bot{TOKEN}/"
jobs = J.Jobs(DB)


def api(methode, dateien=None, **params):
    r = requests.post(API + methode, data=params, files=dateien, timeout=120)
    r.raise_for_status()
    return r.json()["result"]


def senden(chat_id, text, **extra):
    return api("sendMessage", chat_id=chat_id, text=text, **extra)


HILFE = (
    "Befehle:\n"
    "/liste – Videos, die gerendert werden können\n"
    "/render <name> – Video rendern und zur Freigabe schicken\n"
    "/neu <thema> – Skript vom LLM schreiben lassen, dann prüfen und rendern\n"
    "/idee <thema> – Idee nur merken\n"
    "/ideen – gemerkte Ideen\n"
    "/status – letzte Jobs"
)


def tastatur(job_id):
    import json
    return json.dumps({"inline_keyboard": [[
        {"text": "✅ Freigeben", "callback_data": f"ok:{job_id}"},
        {"text": "❌ Ablehnen", "callback_data": f"no:{job_id}"},
    ]]})


# ---------------------------------------------------------------- Befehle

def befehl(chat_id, text):
    teil = text.split(maxsplit=1)
    cmd = teil[0].split("@")[0].lower()
    arg = teil[1].strip() if len(teil) > 1 else ""

    if cmd == "/start":
        senden(chat_id, f"Deine Chat-ID: {chat_id}\n\n" + (HILFE if chat_id in ERLAUBT
               else "Diese ID in ALLOWED_CHAT_IDS eintragen, dann kann ich loslegen."))
        return
    if chat_id not in ERLAUBT:
        return                                  # fremde Chats: keine Antwort

    if cmd in ("/hilfe", "/help"):
        senden(chat_id, HILFE)
    elif cmd == "/liste":
        namen = P.verfuegbar(CFG)
        senden(chat_id, "Verfügbar:\n" + "\n".join(f"• {n}" for n in namen)
               if namen else "Keine Skripte gefunden.")
    elif cmd == "/render":
        try:
            P.json_fuer(CFG, arg)
        except (ValueError, FileNotFoundError) as e:
            senden(chat_id, f"⚠️ {e}\n/liste zeigt, was es gibt.")
            return
        jid = jobs.neu("render", chat_id, name=arg)
        senden(chat_id, f"Job #{jid}: {arg} steht in der Warteschlange.")
    elif cmd == "/neu":
        if not arg:
            senden(chat_id, "Beispiel: /neu Toleranzen und Passungen")
            return
        jid = jobs.neu("skript", chat_id, topic=arg)
        senden(chat_id, f"Job #{jid}: Skript zu \"{arg}\" steht in der Warteschlange.")
    elif cmd == "/idee":
        if not arg:
            senden(chat_id, "Beispiel: /idee Passungen H7/g6")
            return
        jid = jobs.neu("idee", chat_id, topic=arg, status="idee")
        senden(chat_id, f"Idee #{jid} gemerkt: {arg}")
    elif cmd == "/ideen":
        zeilen = [f"#{r['id']} {r['topic']}" for r in jobs.letzte(15, "idee")]
        senden(chat_id, "Ideen:\n" + "\n".join(zeilen) if zeilen else "Keine Ideen.")
    elif cmd == "/status":
        zeilen = [f"#{r['id']} {r['kind']} {r['name'] or r['topic']} – {r['status']}"
                  for r in jobs.letzte(10)]
        senden(chat_id, "\n".join(zeilen) if zeilen else "Noch keine Jobs.")
    else:
        senden(chat_id, "Unbekannt. /hilfe")


def knopf(cb):
    chat_id = cb["message"]["chat"]["id"]
    if chat_id not in ERLAUBT:
        return
    aktion, jid = cb["data"].split(":")
    job = jobs.hole(int(jid))
    erwartet = "skript_fertig" if aktion.startswith("sk_") else "fertig"
    if not job or job["status"] != erwartet:
        api("answerCallbackQuery", callback_query_id=cb["id"],
            text="Schon entschieden oder unbekannt.")
        return
    if aktion.startswith("sk_"):
        skript_knopf(cb, aktion, job)
        return
    if aktion == "ok":
        jobs.setze(job["id"], "freigegeben")
        antwort = f"✅ Job #{job['id']} freigegeben. (Instagram-Upload folgt in Phase 5.)"
    else:
        jobs.setze(job["id"], "abgelehnt")
        antwort = f"❌ Job #{job['id']} abgelehnt."
    api("answerCallbackQuery", callback_query_id=cb["id"], text=antwort[:60])
    api("editMessageReplyMarkup", chat_id=chat_id,
        message_id=cb["message"]["message_id"],
        reply_markup='{"inline_keyboard":[]}')
    senden(chat_id, antwort)


def skript_tastatur(job_id):
    import json
    return json.dumps({"inline_keyboard": [
        [{"text": "▶️ Geprüft, rendern", "callback_data": f"sk_ok:{job_id}"}],
        [{"text": "🔁 Neu schreiben", "callback_data": f"sk_neu:{job_id}"},
         {"text": "🗑 Verwerfen", "callback_data": f"sk_no:{job_id}"}]]})


def skript_knopf(cb, aktion, job):
    chat_id = cb["message"]["chat"]["id"]
    api("answerCallbackQuery", callback_query_id=cb["id"])
    api("editMessageReplyMarkup", chat_id=chat_id,
        message_id=cb["message"]["message_id"],
        reply_markup='{"inline_keyboard":[]}')
    if aktion == "sk_ok":
        jobs.setze(job["id"], "freigegeben")
        rid = jobs.neu("render", chat_id, name=job["name"])
        senden(chat_id, f"Render-Job #{rid} für {job['name']} steht in der Warteschlange.")
    elif aktion == "sk_neu":
        jobs.setze(job["id"], "verworfen")
        nid = jobs.neu("skript", chat_id, topic=job["topic"])
        senden(chat_id, f"Neuer Entwurf als Job #{nid} in der Warteschlange.")
    else:
        jobs.setze(job["id"], "verworfen")
        senden(chat_id, f"Skript #{job['id']} verworfen.")


def skript_job(job):
    chat = job["chat_id"]
    senden(chat, f"▶️ Job #{job['id']}: schreibe Skript zu \"{job['topic']}\" "
                 "(auf dem Pi kann das einige Minuten dauern).")
    name, pfad, meta, text = G.erzeuge(CFG, job["topic"])
    jobs.setze(job["id"], "skript_fertig", result=pfad, name=name)
    senden(chat, text[:3900], reply_markup=skript_tastatur(job["id"]))


# ----------------------------------------------------------------- Worker

def arbeiter():
    """Ein Job nach dem anderen, damit der Pi nicht überlastet wird."""
    while True:
        job = jobs.naechster()
        if not job:
            time.sleep(3)
            continue
        chat = job["chat_id"]
        try:
            if job["kind"] == "skript":
                skript_job(job)
                continue
            senden(chat, f"▶️ Job #{job['id']} startet: {job['name']}")
            letzte = [0.0]

            def melden(t):
                if time.time() - letzte[0] > 20:       # nicht zuspammen
                    letzte[0] = time.time()
                    senden(chat, f"#{job['id']}: {t}")

            mp4 = P.rendern(CFG, job["name"], melden)
            sende, klein = P.fuer_telegram(mp4)
            with open(sende, "rb") as f:
                api("sendVideo", dateien={"video": f}, chat_id=chat,
                    supports_streaming="true",
                    caption=f"Job #{job['id']}: {job['name']}"
                            + (" (verkleinerte Vorschau)" if klein else ""))
            jobs.setze(job["id"], "fertig", result=mp4)
            senden(chat, "Freigeben?", reply_markup=tastatur(job["id"]))
        except Exception as e:
            traceback.print_exc()
            jobs.setze(job["id"], "fehler", info=str(e)[:500])
            try:
                senden(chat, f"⚠️ Job #{job['id']} fehlgeschlagen:\n{str(e)[:800]}")
            except Exception:
                pass


# -------------------------------------------------------------- Hauptschleife

def main():
    threading.Thread(target=arbeiter, daemon=True).start()
    print("Bot läuft. Erlaubte Chats:", sorted(ERLAUBT) or "keine (nur /start)")
    offset = None
    while True:
        try:
            ups = api("getUpdates", timeout=30, offset=offset,
                      allowed_updates='["message","callback_query"]')
        except Exception as e:
            print("Polling-Fehler:", e)
            time.sleep(5)
            continue
        for u in ups:
            offset = u["update_id"] + 1
            try:
                if "callback_query" in u:
                    knopf(u["callback_query"])
                elif "message" in u and u["message"].get("text", "").startswith("/"):
                    befehl(u["message"]["chat"]["id"], u["message"]["text"])
            except Exception:
                traceback.print_exc()


if __name__ == "__main__":
    main()
