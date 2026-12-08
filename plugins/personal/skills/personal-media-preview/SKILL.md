---
name: personal-media-preview
description: >-
  Makes phone-sized previews (short 720p clips, downsized stills, contact
  sheets, decimated GLB) before a render, video, screenshot, point cloud
  or mesh goes to chat or an artifact. Use for "make a preview", "make a
  clip", "contact sheet", "flyover", "show me the result", or any media
  too big for a phone.
disable-model-invocation: true
---

# personal-media-preview

Read
[`../personal-standards/standards/media.md`](../personal-standards/standards/media.md)
for the caps, when a flyover is warranted, and where each preview and the
original go (media.md "Previews and originals"). `preview.py` applies
the numbers; which preview to make and what the frames show are yours.

## Make the preview

```bash
python3 scripts/preview.py clip render.mp4 -o render-clip.mp4
python3 scripts/preview.py flyover sweep.mp4            # writes sweep-flyover.mp4
python3 scripts/preview.py sheet render.mp4 --frames 12
python3 scripts/preview.py stills frame-*.png -d stills
python3 scripts/preview.py glb mesh.glb -o mesh-preview.glb   # needs gltfpack
python3 scripts/preview.py probe anything.mp4           # facts only
```

`scripts/` is relative to this skill's folder (`${CLAUDE_PLUGIN_ROOT}/skills/personal-media-preview/scripts/` in an installed plugin).
`--max-mb` (clip, flyover, glb) tightens the cap, never raises it, for a
slower channel.

The script speeds a source longer than the cap up to fit. When one span
matters more than the whole (the two seconds where a mesh tears), cut that
span out first (`ffmpeg -ss <start> -t <seconds> -i src.mp4 span.mp4`,
re-encoded so the cut lands on the frame rather than the nearest keyframe)
and preview the cut.

Each output prints a JSON line; exit 1 means one stayed over its cap: say so.

## Check before you send

Read the contact sheet (or a still) yourself before reporting success: it's
the cheap way to catch a black frame, a broken camera path, holes or floaters,
and you can't watch a video. Then say what you saw in one line.

## Send it

Per media.md "Where each one goes"; send a clip, flyover, still or contact
sheet with `SendUserFile`, `display: render`.

Write previews to the working directory or the scratchpad, since the Claude
app can open files only there, and keep them out of commits: `.scratch/` or a
gitignored output folder.
