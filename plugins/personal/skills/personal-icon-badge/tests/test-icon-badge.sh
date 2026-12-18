#!/usr/bin/env bash
# Tests for scripts/badge.py against synthetic logos drawn with ImageMagick:
# an opaque square logo, a transparent one, and a full-bleed one whose move
# shows in the corners. Needs python3 and ImageMagick (magick or convert);
# prints SKIP: and passes when ImageMagick is missing, which CI fails on.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
badge="$here/../scripts/badge.py"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }
expect_eq() { if [ "$2" = "$3" ]; then pass "$1"; else fail "$1: expected '$3', got '$2'"; fi; }
# field <json> <dotted.key>: one fact from badge.py's JSON line.
field() { python3 -c 'import json,sys
v=json.loads(sys.argv[1])
for k in sys.argv[2].split("."): v=v[k]
print(str(v).lower() if isinstance(v,bool) else v)' "$1" "$2"; }

if command -v magick >/dev/null; then im=magick
elif command -v convert >/dev/null; then im=convert
else
    echo "SKIP: icon-badge tests: ImageMagick (magick or convert) not on PATH"
    exit 0
fi
# pixel <file> <x> <y>: the pixel's colour as lowercase RRGGBB, then its alpha (0 to 1).
pixel() { "$im" "$1" -format "%[hex:p{$2,$3}] %[fx:p{$2,$3}.a]" info: | awk '{print tolower(substr($1,1,6)), $2}'; }

cd "$work" || exit 1
# Reds fill the whole 120 px square except a white border, so every part of
# the layout lands on logo pixels: the ring and the move show as white.
"$im" -size 120x120 xc:white -fill '#e53e3e' -draw 'rectangle 10,10 109,109' opaque.png
"$im" -size 120x120 xc:none -fill '#e53e3e' -draw 'rectangle 10,10 109,109' clear.png
"$im" -size 120x120 xc:'#e53e3e' bleed.png
"$im" -size 32x32 xc:none -fill black -draw 'rectangle 8,8 23,23' mark.png
"$im" -size 120x80 xc:white wide.png

echo "opaque logo, icon badge"
out=$(python3 -I "$badge" opaque.png --icon mark.png --tint white --fill '#1a1a2e' --variant github --preview preview.png)
expect_eq "exits 0" "$?" "0"
expect_eq "default output name" "$(field "$out" output)" "opaque-github.png"
expect_eq "background from the corner" "$(field "$out" background)" "#ffffff"
expect_eq "badge diameter" "$(field "$out" badge.diameter)" "52.8"
expect_eq "badge centre" "$(field "$out" badge.centre)" "79.5"
expect_eq "logo offset" "$(field "$out" logoOffset)" "12.0"
expect_eq "badge inside the circle crop" "$(field "$out" badgeCircleMarginPx)" "6.02"
expect_eq "same size as the source" "$("$im" opaque-github.png -format '%wx%h' info:)" "120x120"
expect_eq "badge fill at its edge" "$(pixel opaque-github.png 79 98)" "1a1a2e 1"
expect_eq "icon tinted white at the centre" "$(pixel opaque-github.png 79 79)" "ffffff 1"
# Up-left of the badge on the diagonal, inside the ring: logo red is cut to white.
expect_eq "ring cut to the background" "$(pixel opaque-github.png 59 59)" "ffffff 1"
expect_eq "logo outside the ring is kept" "$(pixel opaque-github.png 40 40)" "e53e3e 1"
# The logo's right edge was x=109; moved 12 left it ends at 97.
expect_eq "logo moved left" "$(pixel opaque-github.png 100 20)" "ffffff 1"
expect_eq "logo moved up, border kept" "$(pixel opaque-github.png 20 100)" "ffffff 1"
expect_eq "preview is square and circle side by side" "$("$im" preview.png -format '%wx%h' info:)" "1056x512"

echo "transparent logo, text badge"
out=$(python3 -I "$badge" clear.png --text dev --fill '#2f855a')
expect_eq "exits 0" "$?" "0"
expect_eq "default output from the text" "$(field "$out" output)" "clear-dev.png"
expect_eq "background transparent" "$(field "$out" background)" "transparent"
expect_eq "ring cut to transparent" "$(pixel clear-dev.png 59 59 | cut -d' ' -f2)" "0"
expect_eq "uncovered edge transparent" "$(pixel clear-dev.png 100 20 | cut -d' ' -f2)" "0"
expect_eq "badge fill" "$(pixel clear-dev.png 79 100)" "2f855a 1"
text_pixels=$("$im" clear-dev.png -crop 30x14+65+73 -fill black -fuzz 10% +opaque white -format '%[fx:mean>0]' info:)
expect_eq "text drawn in the badge" "$text_pixels" "1"

echo "full-bleed logo"
out=$(python3 -I "$badge" bleed.png -o out/bleed-plain.png)
expect_eq "exits 0" "$?" "0"
expect_eq "named output in a new folder" "$(field "$out" output)" "out/bleed-plain.png"
expect_eq "no content" "$(field "$out" badge.content)" "none"
expect_eq "background is the logo colour" "$(field "$out" background)" "#e53e3e"
expect_eq "source corners outside the circle" "$(field "$out" sourceOutsideCirclePct)" "$(field "$out" logoOutsideCirclePct)"
out=$(python3 -I "$badge" clear.png --logo-scale 0.5 -o scaled.png)
expect_eq "logo scale reported" "$(field "$out" logoScale)" "0.5"
expect_eq "scaled logo inside the circle" "$(field "$out" logoOutsideCirclePct)" "0.0"
clipped=$(field "$(python3 -I "$badge" clear.png -o unscaled.png)" logoOutsideCirclePct)
expect_eq "unscaled logo clips the circle" "$(python3 -c 'import sys; print(float(sys.argv[1]) > 0)' "$clipped")" "True"

echo "errors"
python3 -I "$badge" wide.png >/dev/null 2>err.txt
expect_eq "non-square source exits 2" "$?" "2"
python3 -I "$badge" missing.png >/dev/null 2>&1
expect_eq "missing source exits 2" "$?" "2"
python3 -I "$badge" opaque.png --text dev --tint white >/dev/null 2>&1
expect_eq "--tint without --icon exits 2" "$?" "2"
python3 -I "$badge" opaque.png --offset 1.5 >/dev/null 2>&1
expect_eq "fraction out of range exits 2" "$?" "2"
python3 -I "$badge" opaque.png -o ./opaque.png >/dev/null 2>&1
expect_eq "output onto the source exits 2" "$?" "2"
out=$(python3 -I "$badge" opaque.png --text '50%' -o percent.png)
expect_eq "text with a percent sign exits 0" "$?" "0"

if [ "$failures" -gt 0 ]; then
    echo "$failures icon-badge test(s) failed" >&2
    exit 1
fi
echo "all icon-badge tests passed"
