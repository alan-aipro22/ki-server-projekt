#!/bin/bash
# Einmalige Einrichtung: lädt Inter Display (freie 1:1-Alternative zu
# Helvetica Now Display) und legt nur die benötigten Schnitte ab.
set -e
FONTDIR="/home/claude/fonts/ttf"
mkdir -p "$FONTDIR"

if [ -f "$FONTDIR/InterDisplay-Black.ttf" ]; then
  echo "Fonts bereits vorhanden: $FONTDIR"
  exit 0
fi

TMP=$(mktemp -d)
curl -sL --max-time 60 -o "$TMP/inter.zip" \
  "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip"
unzip -o -q "$TMP/inter.zip" -d "$TMP/x"

for w in Black Bold SemiBold Medium Regular Light MediumItalic BoldItalic; do
  cp "$TMP/x/extras/ttf/InterDisplay-$w.ttf" "$FONTDIR/"
done

rm -rf "$TMP"
echo "Fertig. $(ls "$FONTDIR" | wc -l) Schnitte in $FONTDIR"
