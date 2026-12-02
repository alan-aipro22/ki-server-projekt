---
name: tiktok-erklaervideo
description: Erstellt fertige, hochkant TikTok-Videos im "Kinetic Typography"-Look komplett per Code — heller Grid-Hintergrund, per-Buchstabe Text-Reveal, das Claude-Sternzeichen als Signature-Element, dunkle Settings-Karten mit gestricheltem Callout, Pills, Handy-Mockups. Kein Sprecher, kein Ton, reine bewegte Typografie. Aktiviere diesen Skill IMMER wenn Alan ein TikTok-, Reels- oder Shorts-Video erstellen, ändern oder nachrendern will, wenn er "mach mir ein Video", "neues Video", "Video über X", "Kurzvideo", "Erklärvideo", "noch eins" oder "render das nochmal" sagt, wenn er einen Content-Plan für seinen 3D-Druck-TikTok-Kanal umsetzen will, oder wenn er nach Caption, Hashtags, Cover oder Upload-Einstellungen für ein Video fragt. Auch aktivieren wenn er nur ein Thema nennt und ein Video daraus erwartet.
---

# TikTok Kinetic-Typo-Video

Erzeugt aus einer JSON-Datei ein sendefertiges, stummes MP4: 1080×1920, 30 fps. Reine bewegte Typografie im Stil von insiderforce.io — heller Grid-Hintergrund, Text baut sich Buchstabe für Buchstabe auf, das Claude-Sternzeichen als wiederkehrendes Signature-Element bei jedem Sektionswechsel.

Kanal-Kontext: reiner 3D-Druck-Tipp-Kanal von Alan und einem Kollegen. **Nichts mit Titan, kein Shop, kein Produktverkauf.** Sprache Deutsch, Fachbegriffe englisch. Keine Kraftwörter.

**Das Video hat keinen Ton.** Kein Sprecher, keine eingebaute Musik. In der TikTok-App danach einen Trending Sound drüberlegen — das gehört zum Look und ist besser fürs Feed-Ranking als selbst erzeugte Musik.

---

## Einmalige Einrichtung

Vor dem ersten Video in einer frischen Umgebung ausführen. Lädt Inter Display (freie 1:1-Alternative zu Helvetica Now Display, der Schrift aus dem Referenzvideo):

```bash
bash scripts/setup_fonts.sh
```

Prüfen, ob es geklappt hat — acht Dateien müssen da sein:
```bash
ls /home/claude/fonts/ttf/
```

Ist der Ordner schon gefüllt, überspringt das Skript den Download automatisch.

## Ablauf

### 1. Videoskript schreiben

Eine JSON-Datei nach dem Muster von `scripts/beispiel.json` anlegen.

**Grundstruktur:**

```json
{
  "name": "ausgabe_dateiname",
  "hook": { "kopf": "5 EINSTELLUNGEN", "hero": "die keiner ändert",
            "bar": "jede dauert 10 Sekunden" },
  "blocks": [ ... ],
  "cta_comment": { ... },
  "cta_follow": { ... }
}
```

| Feld | Bedeutung |
|---|---|
| `name` | Dateiname ohne Endung, ergibt `/mnt/user-data/outputs/<name>.mp4` |
| `hook` | Titelkarte ganz vorne. `kopf` = obere Zeile (wird automatisch GROSS), `hero` = zweite Zeile fett, `bar` = Text im schwarzen Balken darunter, leer lassen wenn kein Balken |
| `blocks` | Liste der Tipp-Abschnitte, siehe unten |
| `cta_comment` | optionale Comment-Bait-Szene ("Kommentier 'WORT'") |
| `cta_follow` | optionale Abschluss-Szene mit Posting-Rhythmus |

**Ein Block (= ein Tipp):**

| Feld | Bedeutung |
|---|---|
| `nummer` | 1, 2, 3 … steuert `#1`, `#2` auf der Sektionskarte davor |
| `befehl` | erscheint als `/befehl` auf der Sektionskarte, z. B. `"temperatur"` |
| `kopf` | kleine Zeile über dem Hero-Wort |
| `hero` | das grosse Wort/die Zahl, automatisch GROSS |
| `rows` | Zeilen für die dunkle Settings-Karte, `[["Label","Wert"], ...]`. `null` = keine Karte |
| `faz` / `faz2` | Fazit-Zeile klein / Fazit-Wort gross am Blockende |
| `pills` | optional, `[["Text","icon"], ...]`. Icons: `check`, `sparkle`, `steps`, `mute`, `arrows` |
| `bullets` | optional, Liste von Stichpunkten mit Sparkle-Aufzählung |
| `phone` | optional `true`, zeigt ein scrollendes Handy-Mockup rechts (z. B. für Slicer-Screenshots) |
| `dur` | optional, Blockdauer in Sekunden. Standard `5.3`, mit `phone` eher `5.9` |

**Nicht mehr als 5–6 Blocks pro Video.** Jeder Block dauert ~5 s, macht bei fünf Blocks plus Hook/CTAs schon fast eine Minute — am oberen Rand dessen, was ohne Sprecher noch trägt.

### 1b. Skript-Datei prüfen — nie ungeprüft rendern

JSON-Syntaxfehler fallen erst beim Laden auf. Vor dem Rendern immer:
```bash
cd /home/claude
python3 skript.json_pfad video.py info    # falsche Reihenfolge zur Erinnerung — siehe unten
```
Richtige Reihenfolge:
```bash
python3 video.py skript.json info
```
Gibt Szenenzahl, Framezahl und Gesamtlänge aus, ohne ein einziges Bild zu rendern. Wirkt die Länge falsch (z. B. viel zu lang durch ein Tippfehler-Duplikat), hier abbrechen statt zu rendern.

### 1c. Mit echter Vertonung: `sync` erst nach Gegenprobe, nie blind

Sobald eine ElevenLabs-Aufnahme da ist, bestimmt sie über `python3 video.py skript.json sync` die Szenendauern — der Wert im JSON-Feld `"dur"` ist nur ein Platzhalter für den `info`-Check davor.

**Vor `sync` immer erst `python3 video.py skript.json segments` laufen lassen** und die Anzahl der erkannten Sprechabschnitte gegen die Satzzahl im Skript prüfen. ElevenLabs erzeugt bei Kommas in langen Sätzen oft zusätzliche kurze Pausen, die `silencedetect` (Standard `minlen=0.55`s in `sync.py`) als eigenen Abschnitt zählt — dann meldet `sync` eine falsche Abschnittszahl im `"sync"`-Feld, obwohl das Skript stimmt. Abhilfe: `minlen` in `sync.sprechabschnitte`/`sync.dauern` testweise zwischen 0.65 und 1.05 variieren, bis die Zahl wieder zur Satzzahl passt (siehe LEKTIONEN.md Punkt 7).

Weicht die tatsächliche Sprechzeit einer Szene stark vom ursprünglichen `"dur"`-Platzhalter ab: absolute Zeitmarken innerhalb der Szene (`t_fahrt`/`t_um` bei `schwenk`, `t_um` bei `geraet`, `t_glow` bei `ams`) skalieren **nicht** automatisch mit und müssen von Hand auf die neue Sprechzeit nachgezogen werden.

### 2. Rendern

**In Etappen, nie am Stück.** Die Umgebung hat 1 CPU-Kern; bei sechs oder mehr Blocks läuft ein Durchlauf über alle Szenen in den Timeout. Hintergrundprozesse mit `&` überleben den Aufruf **nicht**. Rendern ist zum Glück schnell (~3 ms/Frame reiner Text, etwas mehr mit Handy-Mockup) — das Nadelöhr ist der Werkzeugaufruf selbst, nicht die Rechenzeit.

```bash
cd /home/claude
python3 video.py skript.json render 0 4     # erste 4 Szenen (≈ Hook + 1 Tipp)
python3 video.py skript.json render 4 8     # nächste 4
python3 video.py skript.json render 8 13    # Rest inkl. beider CTAs
```

Eine Sektionskarte + ihr Block zählen als 2 Szenen. Bei 5 Blocks sind das: 1 Hook + 5×2 Blocks + 2 CTAs = 13 Szenen — die Etappengrösse 4 ist dafür ein guter Kompromiss zwischen Anzahl Aufrufe und Timeout-Sicherheit.

### 3. Vor dem Ausliefern prüfen

Lücken an Etappengrenzen sind ausgeschlossen, weil `starts[]` zentral aus den Szenenlängen berechnet wird — trotzdem immer gegenprüfen, das ist ein eingebauter Befehl:

```bash
python3 video.py skript.json check
```

Meldet `Lücken: keine` oder listet die fehlenden Framenummern auf. Fehlt etwas, ist das ein echter Fehler (z. B. ein abgebrochener Render-Aufruf) und gehört behoben, nicht überklebt.

Danach encodieren:
```bash
python3 video.py skript.json mux
```

Ein bis zwei Standbilder ziehen und **wirklich anschauen** (`view`), bevor das Video als fertig gemeldet wird:
```bash
ffmpeg -y -ss 8 -i /mnt/user-data/outputs/<name>.mp4 -vframes 1 -vf scale=340:604 check.png
```

Dann `present_files` auf das MP4.

### Mehrere Videos am Stück

Deutlich günstiger als einzeln: erst alle JSON-Dateien schreiben, dann alle `info`-Checks, dann die Render-Aufrufe hintereinander. Die Denkarbeit (Texte, Struktur) fällt einmal für mehrere Videos an statt mehrfach einzeln.

---

## Die Bausteine im Detail

Alles liegt in zwei Modulen, die `video.py` importiert:

- **`kinetic.py`** — Grundgerüst: Hintergrund/Grid, Typo-System (`Run`, `Line`), das Text-Reveal (`TextElement`, per Buchstabe oder per Wort), `Scene`-Basisklasse
- **`parts.py`** — grafische Bausteine: `mark_sprite` (das Claude-Sternzeichen), `prompt_card` (dunkle Settings-Karte), `pill`, `dashed_line`/`dashed_circle` (Callout), `Phone`/`phone_mock` (scrollendes Handy-Mockup)
- **`geraete.py`** — flache Illustrationen von Bambu-Hardware: `a1_mini()`, `p1s()`, `p2s()`, `ams_lite()`, `ams2_pro(hitze=...)`, `bauraum(mm, vergleich, name)` (Druckflächen-Platte), `kamera_pov(t, dur)` (Live-Kamera-Simulation). Immer nach echten Frontfotos zeichnen, nicht aus Schrägaufnahmen ableiten — siehe LEKTIONEN.md Punkt 6.
- **`video.py`** — baut daraus die eigentlichen Szenentypen (`sc_hook`, `sc_sektion`, `sc_block`, `sc_cta_comment`, `sc_cta_follow`, plus die Geräte-Szenen `sc_marke`, `sc_geraet`, `sc_schwenk`, `sc_ams`, `sc_kamera`, `sc_teaser` — Referenzvideo `videos/bambu_starter_drucker/`) und liest sie aus der JSON

### Farbpalette — nicht ändern, das ist der Wiedererkennungswert

Aus dem Referenzvideo exakt vermessen:

| Rolle | Hex |
|---|---|
| Hintergrund | `#EBEBEB` |
| Text schwarz | `#1A1A1A` |
| Karten / Pills | `#2D2D2D` |
| **Akzent (nur beim Titel-Zeichen und beim Comment-CTA)** | `#BF7162` Terrakotta |

Der Terrakotta-Akzent taucht bewusst nur zweimal im ganzen Video auf. Nicht öfter verwenden — genau die Sparsamkeit macht den teuren Look aus.

### Das Claude-Sternzeichen (`parts.mark_sprite`)

11 ungleich lange Speichen aus der Mitte, mit weichem Verlauf und Schlagschatten. Zwei Varianten:
- `pointed=False` — runde Enden, für den kleinen Titel-Akzent (Terrakotta) und die CTA-Zeichen
- `pointed=True` — spitze Enden, für die grossen schwarzen Marks in den Bildecken beim Sektionswechsel

`corner_marks()` in `video.py` fährt bei jedem `sc_sektion(...)`-Aufruf automatisch zwei davon diagonal aus gegenüberliegenden Ecken ein. Das passiert automatisch, dafür muss nichts in der JSON stehen.

### Text-Reveal (`kinetic.TextElement`)

Zwei Modi:
- **`mode="letter"`** — für Hero-Wörter. Jeder Buchstabe wächst von 32 % auf 100 % Grösse und von Hellgrau auf `#1A1A1A`, Startzeiten zufällig über ein kurzes Zeitfenster gestreut (nicht der Reihe nach — genau das sorgt für den lebendigen, leicht chaotischen Aufbau-Effekt aus dem Original)
- **`mode="word"`** — für kleine Kontext-Zeilen. Wörter erscheinen nacheinander von links nach rechts

Lange deutsche Komposita werden automatisch verkleinert (`Line(..., maxw=0.86)`), damit nichts über den Bildrand läuft — Englisch ist im Schnitt kürzer als Deutsch, das musste bei der Übertragung mit eingebaut werden.

### Settings-Karte + Callout (`parts.prompt_card`, `Callout`)

Dunkle, leicht gedrehte Karte mit Label-links/Wert-rechts-Zeilen, Schlagschatten, unten eine `/befehl`-Pille mit gestrichelter Linie **durch einen gestrichelten Kreis** zur Karte. Der Kreis ist das charmante Detail aus dem Original — wirkt handgezeichnet in einem sonst streng geometrischen Layout. Kommt automatisch, wenn ein Block `rows` gesetzt hat.

### Handy-Mockup (`parts.Phone`)

Scrollender Fake-Screenshot auf hellem Kapsel-Sockel. Baut zufälligen (aber reproduzierbaren, per `seed`) Inhalt aus Balken, Karten und Farbstreifen — kein echter Screenshot nötig. Für Blocks mit `"phone": true`. Scrollt nach dem Einfahren langsam weiter, damit die Szene nicht komplett statisch wirkt.

---

## Neue Szenentypen bauen

Alle Szenentypen sind Python-Funktionen in `video.py`, die eine `Scene` zurückgeben und `.add(...)`-Aufrufe für einzelne `El`-Elemente enthalten (`Sprite`, `MarkEl`, `Callout`, `Bar`, `Bullets`, oder `kinetic.TextElement` direkt). Neuer Szenentyp = neue Funktion nach demselben Muster, dann in `build_from_json()` einhängen.

**Testframe vor dem Vollrender**, genau wie bei jeder Bild-Engine:
```python
import video as V
sc = V.build_from_json(json.load(open("skript.json")))
sc[2].render(1.5).save("test.png")   # Sekunde 1.5 der dritten Szene
```
Dann mit `view()` anschauen. Nie 1500 Frames rendern, um erst danach zu sehen, dass eine Position nicht passt.

**Renderzeiten sind hier kein Problem** (anders als bei der alten TTS-Engine) — reiner Text kostet ~3 ms/Frame, das ganze Video unter 10 s Rechenzeit. Das Etappen-Rendern in Schritt 2 ist trotzdem nötig, weil jeder einzelne Werkzeugaufruf ein Zeitlimit hat, unabhängig von der reinen Rechenlast.

---

## Was nach dem Rendern ausgegeben wird

**Das fertige MP4 wird IMMER mit `present_files` ausgeliefert.** Ohne das kann Alan es nicht herunterladen und nicht posten.

Dazu der Caption-Block — sonst nichts. Keine Erklärung, was eingebaut wurde, keine Zusammenfassung der Technik, keine Aufzählung der Änderungen. Alan sieht das Video selbst.

Die Caption kommt immer als **ein Codeblock zum direkten Kopieren**, fertig für TikTok, mit Hashtags am Ende:

```
<Zeile 1: Hook, kürzer als im Video>
<Zeile 2: konkreter Nutzen>
<Zeile 3: Frage an die Zuschauer>

#hashtag1 #hashtag2 #hashtag3 #hashtag4 #hashtag5
```

Danach höchstens noch Cover-Text, Postdatum und der Hinweis auf den Trending Sound in ein bis zwei Zeilen. Alles Weitere nur, wenn Alan danach fragt.

Ausnahme: Wenn etwas schiefgegangen ist oder eine Entscheidung ansteht, wird das gesagt — kurz.

## Standbild-Posts für den WhatsApp-Kanal

`scripts/post.py` erzeugt aus einer JSON einzelne PNGs im Format 1080×1350
(4:5) — derselbe helle Grid-Look, dieselbe Typo, dieselben Bausteine wie
die Videos, nur als Standbild. Referenz: `posts/whatsapp_posts.json`.

```bash
python post.py ../posts/whatsapp_posts.json      # alle Posts
python post.py ../posts/whatsapp_posts.json 2    # nur Post Nr. 2
```

Über `format` wird die Grösse gewählt: `"post"` = 1080×1350 (4:5) für
WhatsApp-Kanal und Instagram, `"pin"` = 1080×1620 (2:3) für Pinterest.
Pinterest stuft andere Seitenverhältnisse messbar ab, deshalb für Pins
immer das 2:3-Format nehmen — derselbe Inhalt kann problemlos zweimal
mit unterschiedlichem `name` und `format` stehen.

**Regeln aus der Recherche zu Instagram-/Pinterest-Posts**, die im Layout
schon fest verdrahtet sind:

- **Ein Blickfang, nicht zwei.** Die Headline dominiert (bis 158 px),
  die Fazit-Zeile liegt deutlich darunter (92 px). Vorher waren beide
  fast gleich gross und der Blick hatte keinen Anker.
- **Headline kurz halten**, drei bis acht Wörter. Passt sie nicht in
  eine Zeile, wird sie erst eine Stufe kleiner gesetzt und erst dann
  umgebrochen — nie beliebig weit verkleinert.
- **Konkrete Zahl ins Bild.** „Düse 220 Grad" schlägt „die richtige
  Temperatur". Zahlen und Messwerte sind der Grund, warum jemand
  einen Post speichert.
- **Ein Farbakzent pro Bild** über `akzent`: genau ein Wort der Headline
  wird Terrakotta. Mehr Farbe nimmt dem Akzent die Wirkung.
- **Sicherheitsrand** von 16 % der Breite, weil die Feeds die Ecken
  abrunden und knapp beschneiden.
- **`merke`-Zeile** als Speicher-Hinweis. Speichern ist auf Pinterest
  das stärkste Ranking-Signal, der Hinweis kostet nur eine Kleinzeile.
- Das `eyebrow`-Feld ist eine dunkle Pille über der Headline und trägt
  das Thema samt Suchbegriff („Bambu Studio · Generic PLA") — auf
  Pinterest zählt Auffindbarkeit mehr als Optik allein.

Drei Typen, alle mit `eyebrow`, `hero`, `akzent`, `faz`, `faz2`, `merke`
und optionalem `deko`:

| `typ` | Aufbau |
|---|---|
| `tipp` | Settings-Karte in der Mitte (`rows`, `karte`, `highlight`) — nur mit echten Bambu-Studio-Bezeichnungen, siehe LEKTIONEN.md Punkt 1 |
| `ankuendigung` | Motiv in der Mitte (`geraet` wie im Video, oder `sim`) plus schwarzer Balken (`bar`) |
| `vergleich` | Zwei Simulationen nebeneinander (`a`/`b` als Modus aus `printer.py`), Pillen darunter (`label_a`, `label_b`) |

Beim `vergleich` sitzen beide Bilder bewusst auf **gleicher Höhe** — versetzt
liesse sich der Unterschied nicht mehr direkt vergleichen, und die untere
Grafik lief in die Fazit-Zeile.

Die Deko-Formen sind heller als im Video: im kürzeren Format nehmen sie
sonst zu viel Fläche ein.

## Zweiter Stil: dunkler Erklär-Look (`scripts/dunkel.py`)

Seit 08.10.2026 gibt es neben dem hellen Kinetic-Typo-Standard oben einen
zweiten, komplett andersartigen Stil — **keine Ablösung, eine zweite
Option.** Vorbild: die LernWerkFabrik-Reels (dunkler technischer
Schnitt, Formel rechnet live, MERKE-Karte am Schluss). Referenz:
`videos/insta_speed_volumen/speed_volumen.mp4` ("Speed 300 – gedruckt
nur 143").

Wann diesen Stil statt des hellen Standards nehmen: wenn das Video einen
**einzelnen überraschenden Mechanismus mit echter Rechnung** zeigt
(Formel, Zahlen, Ursache→Konsequenz), nicht für die üblichen
"5 Tipps"-Breitenformate — dafür bleibt der helle Look Standard.

**Einmalige Einrichtung** (zusätzlich zu Inter):
```bash
bash scripts/setup_fonts_dunkel.sh
```
Lädt Barlow Condensed (OFL, Google Fonts) nach `fonts/barlow/`. Barlow
Condensed hat **keine** ✓/✗/→-Glyphen — dafür weiter `kinetic.F()`
(Inter) verwenden, vorher mit `fontTools` prüfen (`font.getBestCmap()`),
nicht raten.

**Aufbau anders als bei `video.py`:** keine Szenenliste, sondern eine
einzige durchgehende Funktion `frame(t)` über die ganze Videolänge, mit
fest verdrahteten Zeitpunkten. Testframe genauso vorher pruefen:
```bash
python dunkel.py test      # Kontaktbogen der Schluesselmomente
python dunkel.py render    # alle Frames
python dunkel.py mux       # zu MP4
```

**Beat-Formel des Stils** (siehe LEKTIONEN.md Punkt 9 für Details):
paradoxer Hook → Ursache in einer durchgehenden Kamerafahrt (kein
Szenenschnitt) → Formel baut sich live auf, Zahl zählt hoch → Konsequenz
rot, Lösung grün → MERKE-Karte mit Falsch/Richtig.

**Settings-Karten und technische Werte weiterhin nur aus echten
Bambu-Studio-Screenshots** — Lektion 1 gilt in diesem Stil genauso.

### Vertonen: Zeitverzerrung statt Szenengrenzen

Weil es keine Szenen gibt, funktioniert das übliche `durations`-Sync aus
Punkt 7 hier nicht direkt. Stattdessen (`scripts/speed_voice.py` als
Vorlage):

1. Zehn (oder so viele wie nötig) Ankerpunkte in der **stummen** Fassung
   festlegen — die `t0`-Werte der Überschriften/Panels im Code.
2. Aufnahme mit `faster-whisper` transkribieren, Startzeit jedes
   entsprechenden Wortes in der **echten** Aufnahme ablesen.
3. Eine stückweise lineare Zeitverzerrung bauen: neue Zeit → alte Zeit,
   zwischen den Ankerpunkten interpoliert.
4. `frame(t)` aus `dunkel.py` bleibt unverändert, wird nur mit der
   verzerrten Zeit aufgerufen statt mit `t` direkt.

Das erspart, Dutzende Zeitkonstanten einzeln nachzuziehen, wenn die
Aufnahme länger oder kürzer als die stumme Fassung ist.

## Upload

Nach dem Rendern immer das komplette Post-Paket mitliefern: Caption, Hashtags, Cover, Datum, Einstellungen. Details in `references/upload.md`.

Wichtiger Unterschied zur alten Engine: **kein eigenes Musikbett mehr eingebaut.** Der Hinweis auf den Trending Sound gehört deshalb fest ins Post-Paket, nicht nur als Fussnote.
