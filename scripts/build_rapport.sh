#!/usr/bin/env bash
# Génère docs/RAPPORT.pdf à partir de docs/RAPPORT.md (pandoc + Chrome sans interface).
set -euo pipefail
cd "$(dirname "$0")/../docs"
pandoc RAPPORT.md -f markdown -t html5 -s --css rapport.css --metadata title="Coach Course" \
  --metadata pagetitle="Coach Course" -V title= -o pdf/rapport.html
cp architecture.svg pdf/
CHROME=${CHROME:-google-chrome}
"$CHROME" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="$PWD/RAPPORT.pdf" "file://$PWD/pdf/rapport.html"
