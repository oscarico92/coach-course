#!/usr/bin/env bash
# Génère docs/pdf/RAPPORT_markdown.pdf à partir de docs/RAPPORT.md (pandoc + Chrome sans interface).
# Version de travail : le rapport rendu est docs/RAPPORT.pdf (modèle ECE, source Word docs/RAPPORT.docx).
set -euo pipefail
cd "$(dirname "$0")/../docs"
pandoc RAPPORT.md -f markdown -t html5 -s --css rapport.css --metadata title="Coach Course" \
  --metadata pagetitle="Coach Course" -V title= -o pdf/rapport.html
cp architecture.svg pdf/
CHROME=${CHROME:-google-chrome}
"$CHROME" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="$PWD/pdf/RAPPORT_markdown.pdf" "file://$PWD/pdf/rapport.html"
