#!/usr/bin/env bash
# Publish a new resume: download the PDF from Overleaf, then run
#   bash update-resume.sh                 # uses the newest PDF in ~/Downloads (asks first)
#   bash update-resume.sh path/to/cv.pdf  # or a specific file
# Copies it over the site's resume, commits just that file, and pushes; the site updates in ~1 minute.
set -euo pipefail
cd "$(dirname "$0")"
dest="static/assets/docs/VishrutSachan_Resume.pdf"

src="${1:-$(ls -t "$HOME"/Downloads/*.pdf 2>/dev/null | head -1 || true)}"
if [ -z "$src" ] || [ ! -f "$src" ]; then
  echo "No PDF found. Download it from Overleaf, or pass the path: bash update-resume.sh ~/Downloads/resume.pdf"
  exit 1
fi
if [ "$(head -c 5 "$src")" != "%PDF-" ]; then
  echo "$src is not a PDF."
  exit 1
fi
if cmp -s "$src" "$dest"; then
  echo "That PDF is already the site's resume. Nothing to do."
  exit 0
fi

if [ $# -eq 0 ]; then
  read -r -p "Publish $(basename "$src") (saved $(date -r "$src" '+%d %b %H:%M')) as the resume? [y/N] " ok
  [ "${ok,,}" = "y" ] || { echo "Cancelled."; exit 0; }
fi

git pull --rebase --autostash -q   # in case the resume was also updated on github.com
cp "$src" "$dest"
git add "$dest"
git commit -q -m "Update resume"
git push -q
echo "Published. Live in about a minute: https://notvishrut.me/$dest"
