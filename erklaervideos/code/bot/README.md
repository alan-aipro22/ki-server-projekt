# Telegram-Bot (Phase 2)

Kann: Skripte per LLM schreiben (Phase 3), Videos rendern, das MP4 in Telegram schicken, per Knopf freigeben oder ablehnen. Kein Instagram-Upload und keine Vertonung (Phase 4 und 5).

## 1. Bot anlegen

1. In Telegram `@BotFather` öffnen, `/newbot`, Namen vergeben.
2. Den Token kopieren. Er ist ein Passwort, nicht weitergeben.

## 2. Auf dem Pi einrichten

Ordner `bot/` zusammen mit `scripts/` und `videos/` nach `~/tiktok/` kopieren (siehe PI_SETUP.md), dann:

```bash
cd ~/tiktok
source .venv/bin/activate
pip install requests
cp bot/bot.env.example bot/bot.env
nano bot/bot.env        # TELEGRAM_TOKEN und Pfade eintragen
cd bot && python bot.py
```

## 3. Chat-ID eintragen

Dem Bot in Telegram `/start` schicken. Er antwortet mit deiner Chat-ID. Deine ID und die deines Kollegen in `ALLOWED_CHAT_IDS` eintragen (kommagetrennt), Bot neu starten. Solange die Liste leer ist, reagiert er nur auf `/start`. Fremde Chats bekommen nie eine Antwort.

## 4. Befehle

| Befehl | Wirkung |
|---|---|
| `/liste` | zeigt `videos/<name>/<name>.json`, die sich rendern lassen |
| `/render <name>` | Job in die Warteschlange, Fortschritt per Nachricht, am Ende Video plus Knöpfe |
| `/neu <thema>` | Skript vom LLM schreiben lassen (siehe Abschnitt 5) |
| `/idee <thema>` | Idee nur merken |
| `/ideen`, `/status` | Überblick |

Jobs laufen nacheinander, nie parallel. Ist das MP4 größer als ca. 48 MB, schickt der Bot eine verkleinerte Vorschau, das Original bleibt in `out/`.

## 5. Skript-Generator (Phase 3)

Ollama auf dem Pi installieren und ein kleines Modell laden:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:4b
```

Test ohne Bot (schreibt nach `videos/mb_<thema>_<datum>/`):

```bash
cd ~/tiktok/bot && source ../.venv/bin/activate
python skript_gen.py "Toleranzen und Passungen"
```

Ablauf im Bot:

1. `/neu <thema>`: Das LLM schreibt Skript, Caption und Hashtags. Das Schema wird von Ollama erzwungen, der Code ergänzt Namen, Dauer und Abschlussszene und prüft auf verbotene Formulierungen (Lektion 3). Bei Fehlern gibt es einen zweiten Versuch.
2. Du bekommst das Skript und eine **Prüfliste mit jeder Zahl** aus dem Text, dazu die Quellenvorschläge des Modells. Wert für Wert gegen Tabellenbuch, Norm oder Datenblatt prüfen.
3. Knöpfe: **Geprüft, rendern** (startet den Render-Job), **Neu schreiben** oder **Verwerfen**.
4. Falsche Werte kannst du direkt in `videos/<name>/<name>.json` korrigieren, bevor du auf „rendern" drückst. Caption und Prüfliste liegen in `<name>.meta.json`.

Die Konfiguration steht in `bot.env` (`LLM_URL`, `LLM_MODEL`, `KANAL_THEMA`, Abschlussszene). Für den späteren Server ändert sich nur `LLM_URL`. Ein grösseres Modell (z. B. `qwen3:8b`) ist langsamer, schreibt aber meist besser.

Die Videos sind noch stumm, die Vertonung folgt in Phase 4.

## 6. Dauerbetrieb

```bash
sudo cp bot/tiktok-bot.service /etc/systemd/system/
sudo nano /etc/systemd/system/tiktok-bot.service      # <benutzer> ersetzen
sudo systemctl enable --now tiktok-bot
journalctl -u tiktok-bot -f                           # Log ansehen
```

## Stand

Ungetestet: geschrieben, aber noch nicht gegen Telegram oder auf dem Pi ausgeführt. Auf dieser Entwicklungsmaschine ist kein Python installiert. Beim ersten Lauf Fehler bitte melden.
