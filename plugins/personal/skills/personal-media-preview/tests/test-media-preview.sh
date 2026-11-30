#!/usr/bin/env bash
# Tests for scripts/preview.py against synthetic sources: ffmpeg test patterns,
# temporal noise that H.264 can't compress, and a generated sphere mesh
# (make-mesh.py). Needs ffmpeg, ffprobe and python3, and gltfpack for the glb
# tests; prints SKIP: and passes when one is missing, which CI fails on.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
preview="$here/../scripts/preview.py"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
failures=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; failures=$((failures + 1)); }
expect_eq() { if [ "$2" = "$3" ]; then pass "$1"; else fail "$1: expected '$3', got '$2'"; fi; }
expect_le() { if [ "$2" -le "$3" ]; then pass "$1"; else fail "$1: $2 is over $3"; fi; }
# field <json> <key>: one fact from preview.py's JSON line.
field() { python3 -c 'import json,sys; v=json.loads(sys.argv[1]).get(sys.argv[2]); print(str(v).lower() if isinstance(v,bool) else v)' "$1" "$2"; }

if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
    echo "SKIP: media-preview tests: ffmpeg or ffprobe not on PATH"
    exit 0
fi

cd "$work" || exit 1
# A 30-second landscape source above 720p and a 4-second portrait one, encoded
# fast; the preview's own encode is what's under test. 15 fps keeps the frame
# count low while 3x speed-up still takes it past the 30 fps cap.
ffmpeg -v error -f lavfi -i testsrc2=size=1600x900:rate=15:duration=30 \
    -c:v libx264 -preset ultrafast -pix_fmt yuv420p landscape.mp4
ffmpeg -v error -f lavfi -i testsrc2=size=1080x1920:rate=30:duration=4 \
    -c:v libx264 -preset ultrafast -pix_fmt yuv420p portrait.mp4
ffmpeg -v error -f lavfi -i testsrc2=size=4000x3000 -frames:v 1 big.png
ffmpeg -v error -f lavfi -i testsrc2=size=640x480 -frames:v 1 small.png

echo "clip"
out=$(python3 "$preview" clip landscape.mp4 -o clip.mp4)
expect_eq "clip exits 0" "$?" "0"
expect_eq "clip kind" "$(field "$out" kind)" "clip"
expect_eq "clip is H.264" "$(field "$out" codec)" "h264"
expect_eq "clip is yuv420p" "$(field "$out" pixFmt)" "yuv420p"
expect_eq "clip width 1280" "$(field "$out" width)" "1280"
expect_eq "clip height 720" "$(field "$out" height)" "720"
expect_eq "clip sped up to 10 s" "$(field "$out" durationSeconds)" "10.0"
expect_eq "clip speed factor" "$(field "$out" speedFactor)" "3.0"
expect_eq "clip caps fps at 30" "$(field "$out" fps)" "30.0"
expect_le "clip within 8 MB" "$(field "$out" sizeBytes)" 8000000
expect_eq "clip moov before mdat" "$(field "$out" moovBeforeMdat)" "true"
expect_eq "clip has no audio" "$(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 clip.mp4)" ""

echo "portrait and short sources"
out=$(python3 "$preview" clip portrait.mp4 -o portrait-clip.mp4)
expect_eq "portrait height 1280" "$(field "$out" height)" "1280"
expect_eq "portrait width 720" "$(field "$out" width)" "720"
expect_eq "short source not slowed" "$(field "$out" speedFactor)" "1.0"
expect_eq "short source keeps its length" "$(field "$out" durationSeconds)" "4.0"

echo "flyover"
out=$(python3 "$preview" flyover landscape.mp4 -o tour.mp4)
expect_eq "flyover kind" "$(field "$out" kind)" "flyover"
expect_eq "flyover is labelled in the name" "$(field "$out" path)" "tour-flyover.mp4"
expect_eq "flyover keeps 30 s under the 60 s cap" "$(field "$out" durationSeconds)" "30.0"
expect_le "flyover within 15 MB" "$(field "$out" sizeBytes)" 15000000
out=$(python3 "$preview" flyover portrait.mp4)
expect_eq "flyover default name" "$(field "$out" path)" "portrait-flyover.mp4"

echo "size cap"
# Full-frame temporal noise defeats motion prediction, so every frame costs
# nearly its raw size: the worst case for the size cap. Small and short keeps
# the test fast; --max-mb shrinks the cap to match. The bitrate ceiling has to
# hold even full-strength noise under the cap, in one encode or a retry.
ffmpeg -v error -f lavfi -i "color=c=gray:s=320x240:r=30:d=2" -vf "noise=alls=25:allf=t+u" \
    -c:v libx264 -crf 0 -preset ultrafast -pix_fmt yuv420p noise25.mkv
ffmpeg -v error -f lavfi -i "color=c=gray:s=320x240:r=30:d=2" -vf "noise=alls=100:allf=t+u" \
    -c:v libx264 -crf 0 -preset ultrafast -pix_fmt yuv420p noise100.mkv
for strength in 25 100; do
    out=$(python3 "$preview" clip "noise$strength.mkv" -o "noise$strength.mp4" --max-mb 0.1)
    expect_eq "noise $strength exits 0" "$?" "0"
    expect_eq "noise $strength within cap" "$(field "$out" withinCap)" "true"
    expect_le "noise $strength under 0.1 MB" "$(field "$out" sizeBytes)" 100000
    # Each encoder gets 3 tries, and a GPU box can use NVENC's and then x264's.
    expect_le "noise $strength took at most 6 encodes" "$(field "$out" encodes)" 6
done
expect_eq "noise reports its bitrate ceiling" "$(field "$out" maxrateKbps | grep -cE '^[0-9]+$')" "1"
out=$(python3 "$preview" clip noise25.mkv -o noise-wide.mp4 --max-mb 50)
expect_eq "--max-mb never raises the clip cap" "$(field "$out" capBytes)" "8000000"
# NVENC can't go under a cap on very noisy sources (it has a rate floor), so
# a clip still over the cap after its retries is encoded again with x264. Fake
# ffmpeg and probe: NVENC always makes 10 MB, x264 1 MB. A second case has NVENC
# fit the cap, which must not fall back.
out=$(python3 - "$preview" <<'EOF'
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("preview", sys.argv[1])
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)

def run(nvenc_bytes):
    used = []
    def fake_ffmpeg(*args):
        used.append(args[args.index("-c:v") + 1])
    preview._ffmpeg = fake_ffmpeg
    def fake_probe(path):
        if path.name == "src.mp4":
            return {"durationSeconds": 10.0}
        return {"sizeBytes": nvenc_bytes if "nvenc" in used[-1] else 1_000_000}
    preview.probe = fake_probe
    facts = preview.make_video(Path("src.mp4"), Path("out.mp4"), preview.CLIP, "h264_nvenc")
    return facts["encoder"], facts["encodes"], facts["withinCap"], used

fell = run(10_000_000)
held = run(1_000_000)
print(json.dumps({
    "fellEncoder": fell[0], "fellEncodes": fell[1], "fellWithin": fell[2],
    "fellOrder": ",".join(fell[3]),
    "heldEncoder": held[0], "heldEncodes": held[1], "heldWithin": held[2],
}))
EOF
)
expect_eq "NVENC over the cap falls back to libx264" "$(field "$out" fellEncoder)" "libx264"
expect_eq "fallback counts every encode" "$(field "$out" fellEncodes)" "4"
expect_eq "fallback output fits the cap" "$(field "$out" fellWithin)" "true"
expect_eq "fallback runs NVENC's retries first" "$(field "$out" fellOrder)" "h264_nvenc,h264_nvenc,h264_nvenc,libx264"
expect_eq "NVENC within the cap is kept" "$(field "$out" heldEncoder)" "h264_nvenc"
expect_eq "NVENC within the cap takes one encode" "$(field "$out" heldEncodes)" "1"
# Every encode over the cap, which real sources almost never manage: fake
# ffmpeg and probe so the retry loop runs out, then check the facts describe
# the last encode, not a rate lowered for an encode that never ran.
out=$(python3 - "$preview" <<'EOF'
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("preview", sys.argv[1])
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
rates = []
preview._ffmpeg = lambda *args: rates.append(int(args[args.index("-maxrate") + 1].rstrip("k")))
preview.probe = lambda path: {"durationSeconds": 10.0} if path.name == "src.mp4" else {"sizeBytes": 10_000_000}
facts = preview.make_video(Path("src.mp4"), Path("over.mp4"), preview.CLIP, "libx264")
print(json.dumps({"encodes": facts["encodes"], "reported": facts["maxrateKbps"], "lastUsed": rates[-1]}))
EOF
)
expect_eq "overshoot: every encode ran" "$(field "$out" encodes)" "3"
expect_eq "overshoot: reported rate is the last one used" "$(field "$out" reported)" "$(field "$out" lastUsed)"

echo "stills"
out=$(python3 "$preview" stills big.png small.png -d stills)
expect_eq "stills exits 0" "$?" "0"
big=$(printf '%s\n' "$out" | sed -n 1p)
small=$(printf '%s\n' "$out" | sed -n 2p)
expect_eq "big still fits 2048" "$(field "$big" width)" "2048"
expect_eq "big still keeps aspect" "$(field "$big" height)" "1536"
expect_eq "small still not upscaled" "$(field "$small" width)" "640"
expect_eq "still is JPEG" "$(field "$big" codec)" "mjpeg"

echo "outputs never overwrite a source"
# A 3000x2000 JPEG run in its own folder, the case that overwrote the original.
mkdir -p inplace
ffmpeg -v error -f lavfi -i testsrc2=size=3000x2000 -frames:v 1 -q:v 2 inplace/shot.jpg
cp inplace/shot.jpg "$work/shot.before"
out=$(cd inplace && python3 "$preview" stills shot.jpg)
expect_eq "in-place still exits 0" "$?" "0"
expect_eq "in-place source is unchanged" "$(cmp -s inplace/shot.jpg "$work/shot.before" && echo same || echo changed)" "same"
expect_eq "in-place still gets a -preview name" "$(field "$out" path)" "shot-preview.jpg"
expect_eq "in-place preview is 2048 wide" "$(field "$out" width)" "2048"
# The same folder spelled in another case: the same folder on macOS, so the
# -preview fallback must cover it here too, with nothing on disk to compare.
out=$(cd inplace && python3 "$preview" stills shot.jpg -d ../INPLACE)
expect_eq "other-case folder leaves the source unchanged" "$(cmp -s inplace/shot.jpg "$work/shot.before" && echo same || echo changed)" "same"
expect_eq "other-case folder gets a -preview name" "$(field "$out" path)" "../INPLACE/shot-preview.jpg"
# Two sources, same stem, different folders, one output folder: refused before
# any file is written, naming both.
mkdir -p a b
ffmpeg -v error -f lavfi -i testsrc2=size=640x480 -frames:v 1 a/0001.png
ffmpeg -v error -f lavfi -i testsrc2=size=320x240 -frames:v 1 b/0001.png
if python3 "$preview" stills a/0001.png b/0001.png -d collide >"$work/collide.out" 2>"$work/collide.err"; then
    fail "same-stem stills should be refused"
else
    pass "same-stem stills refused"
fi
expect_eq "refusal names both sources" "$(grep -c 'a/0001.png' "$work/collide.err"):$(grep -c 'b/0001.png' "$work/collide.err")" "1:1"
expect_eq "refusal writes nothing" "$(ls collide 2>/dev/null | wc -l | tr -d ' ')" "0"
# Separate runs don't check each other: the second replaces the first's output
# in the shared folder, as any rerun replaces its own earlier output.
python3 "$preview" stills a/0001.png -d separate >/dev/null
python3 "$preview" stills b/0001.png -d separate >/dev/null
expect_eq "separate runs: second replaces the first's output" "$(ls separate | wc -l | tr -d ' ')" "1"
# The same source named twice is one output, not a collision.
expect_eq "repeated source is not refused" "$(python3 "$preview" stills a/0001.png a/0001.png -d twice >/dev/null 2>&1; echo $?)" "0"
# Stems that differ only in case are one file on macOS and Windows, so they're
# refused everywhere (conservative on Linux, where they'd be two files).
mkdir -p c
cp a/0001.png c/Shot.png
cp b/0001.png c/shot.png
expect_eq "case-only stem clash is refused" "$(python3 "$preview" stills c/Shot.png c/shot.png -d casey >/dev/null 2>&1; echo $?)" "1"
# An explicit -o onto the source gets the same -preview treatment.
cp landscape.mp4 "$work/landscape.before"
out=$(python3 "$preview" clip landscape.mp4 -o landscape.mp4)
expect_eq "clip onto its source leaves it unchanged" "$(cmp -s landscape.mp4 "$work/landscape.before" && echo same || echo changed)" "same"
expect_eq "clip onto its source writes -preview" "$(field "$out" path)" "landscape-preview.mp4"

echo "sheet"
out=$(python3 "$preview" sheet landscape.mp4 -o sheet.jpg --frames 12)
expect_eq "sheet is 4 tiles wide" "$(field "$out" width)" "1920"
expect_eq "sheet records frame count" "$(field "$out" frames)" "12"

echo "probe"
out=$(python3 "$preview" probe landscape.mp4)
expect_eq "probe reads duration" "$(field "$out" durationSeconds)" "30.0"
expect_eq "probe reports the default muxer's atom order" "$(field "$out" moovBeforeMdat)" "false"

echo "glb"
# A PATH holding only what preview.py needs besides gltfpack.
mkdir -p nogltf
for tool in python3 ffmpeg ffprobe; do ln -s "$(command -v "$tool")" "nogltf/$tool"; done
if PATH="$work/nogltf" python3 "$preview" glb missing.glb >"$work/out" 2>&1; then
    fail "glb without gltfpack should fail"
elif grep -qF "gltfpack" "$work/out"; then
    pass "glb names the missing tool"
else
    fail "glb error doesn't name gltfpack"
fi
if ! command -v gltfpack >/dev/null; then
    echo "SKIP: media-preview glb tests: gltfpack not on PATH (npm install gltfpack)"
else
    python3 "$here/make-mesh.py" sphere.glb
    tris() { python3 "$here/make-mesh.py" --triangles "$1"; }
    expect_eq "fixture has 50,000 triangles" "$(tris sphere.glb)" "50000"
    out=$(python3 "$preview" glb sphere.glb -o sphere-preview.glb)
    expect_eq "glb exits 0" "$?" "0"
    expect_eq "glb output is GLB" "$(head -c 4 sphere-preview.glb)" "glTF"
    expect_eq "glb keeps half the triangles first" "$(field "$out" simplifyRatio)" "0.5"
    if [ "$(tris sphere-preview.glb)" -lt 50000 ]; then pass "glb has fewer triangles"; else fail "glb kept $(tris sphere-preview.glb) triangles"; fi
    expect_le "glb is smaller than its source" "$(field "$out" sizeBytes)" "$(wc -c < sphere.glb)"
    out=$(python3 "$preview" glb sphere.glb -o sphere-tight.glb --max-mb 0.03)
    expect_eq "tight glb fits" "$(field "$out" withinCap)" "true"
    if python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) < 0.5 else 1)' "$(field "$out" simplifyRatio)"; then
        pass "glb loop decimated further to fit"
    else
        fail "glb loop stayed at ratio $(field "$out" simplifyRatio)"
    fi
fi

if [ "$failures" -gt 0 ]; then
    echo "$failures media-preview test(s) failed" >&2
    exit 1
fi
echo "all media-preview tests passed"
