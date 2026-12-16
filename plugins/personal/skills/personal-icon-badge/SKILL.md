---
name: personal-icon-badge
description: >-
  Makes a badged variant of an existing square logo: the logo shifts up
  and left and a circle badge (an icon or short text) sits in the lower
  right, inside both the square and the circle crop. Use for "badge this
  icon", "a GitHub app variant of this logo", "dev and stg icons",
  "environment icon", "add a corner badge".
disable-model-invocation: true
---

# personal-icon-badge

One logo, many variants: a GitHub App or OAuth app icon, a `dev` or `stg`
build, anything that needs to say which flavour it is. The layout is fixed
so every variant reads as one family; `badge.py` applies it, and which
badge, colour and name each variant gets is yours.

## The layout

As fractions of the icon's side, from the reference icon (a 120 px logo
with a GitHub badge):

| Part | Value |
| --- | --- |
| Logo | moved up and left by 0.10, same size |
| Badge circle | diameter 0.44, centre at 0.6625 on both axes |
| Ring | 0.022 wide around the badge, knocked out of the logo to the background |
| Badge content | an icon in 0.6 of the badge, or text in 0.72 x 0.42 of it |

The badge's far edge sits 0.05 inside the inscribed circle, so a circular
crop (an avatar, an app tile) keeps all of it. The ring takes the logo's
background: its corner colour when opaque, transparent when not.

## Make a variant

Ask the Owner for what isn't given: the badge content (an icon file, or
text of three letters or fewer), its colour, and the variant names. The
default fill is the reference's navy, `#1a1a2e`.

```bash
python3 scripts/badge.py logo.png --icon github-mark.svg --tint white --variant github --preview .scratch/github-preview.png
python3 scripts/badge.py logo.png --text dev --fill '#2f855a' --preview .scratch/dev-preview.png
python3 scripts/badge.py logo.svg --size 1024 --text stg --fill '#b7791f' -o icons/logo-stg.png
```

`scripts/` is relative to this skill's folder (`${CLAUDE_PLUGIN_ROOT}/skills/personal-icon-badge/scripts/` in an installed plugin).
The output defaults to `<logo>-<variant>.png` beside the source, the
variant taken from `--variant`, the text, or the icon's file name. Make
each variant from the original logo, never from another variant. Work
from the largest source there is (an SVG with `--size`, or 1024 px) and
downscale afterwards: a badge drawn at 32 px loses its ring.

`--tint` recolours a single-colour icon, such as the black GitHub mark on
a dark badge. `--logo-scale` shrinks the logo about its centre before it
moves, for a logo that fills its square. It needs ImageMagick (`magick` or
`convert`); `--text` also needs a font, from `fc-match` or `--font FILE`.
Exit 2 is a usage or ImageMagick error, printed on stderr.

## Check before you send

`badge.py` prints one JSON line of facts. Two need your judgement:

- `logoOutsideCirclePct` above `sourceOutsideCirclePct`: the move pushed
  logo pixels out of the circle crop. Rerun with `--logo-scale` (try 0.85)
  until they match, or show the Owner the clipped preview and ask.
- `background` names the colour the ring and the uncovered edges took. If
  it's wrong (a logo whose corner pixel isn't its background), say so: the
  source needs a transparent background first.

Then read the preview yourself (`--preview`: the square and its circle
crop side by side, on a checkerboard) for a badge that hides the logo's
mark or text too small to read, and send it with `SendUserFile`,
`display: render`. Write previews to `.scratch/` or the scratchpad, never
beside the icons.
