#!/usr/bin/env python3
"""Add a corner badge to a square logo, so one icon has variants (GitHub, dev, stg).

The geometry is fixed as fractions of the icon's side, measured from the
reference icon in SKILL.md: the logo moves up and left, a ring around the
badge is knocked out of it, and the badge circle sits in the lower right,
inside the inscribed circle so a circular crop (an avatar) keeps all of it.

Writes the badged PNG, optionally a preview (square and circle crop side by
side), and prints one JSON line of facts. It judges nothing about the result.

Usage:
    badge.py SRC [--icon ICON | --text TEXT] [--fill COLOR] [-o OUT] [--preview PNG]

Needs ImageMagick: `magick` (7) or `convert` (6) on PATH. An SVG source or
icon needs ImageMagick's SVG delegate (librsvg).
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

# Fractions of the icon's side, measured from the 120 px reference icon.
BADGE_DIAMETER = 0.44  # 53 px
BADGE_CENTRE = 0.6625  # 79.5 px on both axes
GAP = 0.022  # the knocked-out ring between badge and logo, 2.6 px
LOGO_OFFSET = 0.10  # the logo moves up and left by this much, 12 px
ICON_SCALE = 0.6  # the badge's icon fits in this fraction of the badge
TEXT_BOX = (0.72, 0.42)  # the badge's text fits in this box, as fractions of the badge
DEFAULT_FILL = "#1a1a2e"  # the reference badge's navy
DEFAULT_FOREGROUND = "white"
CORNER_FUZZ = "3%"  # tolerance for "this pixel is the background colour"
PREVIEW_SIDE = 512
PREVIEW_GUTTER = 32


@dataclass(frozen=True)
class Geometry:
    side: int
    centre: float
    radius: float
    gap: float
    offset: float
    logo_scale: float

    @property
    def knockout_radius(self) -> float:
        return self.radius + self.gap

    @property
    def circle_margin(self) -> float:
        """How far the badge's far edge sits inside the inscribed circle (negative: outside)."""
        half = self.side / 2
        return half - ((self.centre - half) * math.sqrt(2) + self.radius)


def main() -> int:
    args = _parse_args()
    magick = _imagemagick()
    src = Path(args.src)
    out = Path(args.output) if args.output else _default_output(src, args)
    if out.resolve() == src.resolve():
        _fail(f"{out} is the source; each variant is made from the original, so write it elsewhere")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        norm = work / "source.png"
        _run(magick, *_read(src, args.size), "-alpha", "set", f"PNG32:{norm}")
        width, height = (int(v) for v in _query(magick, norm, "%w %h").split())
        if width != height:
            _fail(f"{src} is {width}x{height}; square it first, or pass --size N for an SVG")
        geometry = Geometry(
            side=width,
            centre=args.badge_centre * width,
            radius=args.badge_diameter * width / 2,
            gap=args.gap * width,
            offset=args.offset * width,
            logo_scale=args.logo_scale,
        )
        background = _background(magick, norm)
        logo = work / "logo.png"
        _place_logo(magick, norm, logo, geometry)
        badge = work / "badge.png"
        _draw_badge(magick, badge, geometry, args)
        out.parent.mkdir(parents=True, exist_ok=True)
        _compose(magick, logo, badge, background, out)
        facts = {
            "output": str(out),
            "side": geometry.side,
            "background": background or "transparent",
            "badge": {
                "centre": round(geometry.centre, 2),
                "diameter": round(geometry.radius * 2, 2),
                "gap": round(geometry.gap, 2),
                "fill": args.fill,
                "content": "icon" if args.icon else "text" if args.text else "none",
            },
            "logoOffset": round(geometry.offset, 2),
            "logoScale": geometry.logo_scale,
            "badgeCircleMarginPx": round(geometry.circle_margin, 2),
            "sourceOutsideCirclePct": _outside_circle_pct(magick, norm, background, work),
            "logoOutsideCirclePct": _outside_circle_pct(magick, logo, background, work),
        }
        if args.preview:
            preview = Path(args.preview)
            preview.parent.mkdir(parents=True, exist_ok=True)
            _preview(magick, out, preview, geometry.side)
            facts["preview"] = str(preview)
    print(json.dumps(facts))
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("src", help="the square logo (PNG, JPEG, WebP or SVG)")
    content = parser.add_mutually_exclusive_group()
    content.add_argument("--icon", help="an image to centre in the badge, such as the GitHub mark")
    content.add_argument("--text", help="short text for the badge, such as dev or stg")
    parser.add_argument("--fill", default=DEFAULT_FILL, help=f"the badge colour (default {DEFAULT_FILL})")
    parser.add_argument("--tint", help="recolour the icon's opaque pixels to this colour")
    parser.add_argument("--text-color", default=DEFAULT_FOREGROUND, help="the text colour (default white)")
    parser.add_argument("--font", help="a font file or name for --text (default: fontconfig's bold sans)")
    parser.add_argument("--icon-scale", type=_fraction, default=ICON_SCALE, help="the icon's box, as a fraction of the badge")
    parser.add_argument("--size", type=int, help="resize the source to N x N first (needed for an SVG)")
    parser.add_argument("--logo-scale", type=_fraction, default=1.0, help="shrink the logo about its centre before moving it")
    parser.add_argument("--badge-diameter", type=_fraction, default=BADGE_DIAMETER, help=argparse.SUPPRESS)
    parser.add_argument("--badge-centre", type=_fraction, default=BADGE_CENTRE, help=argparse.SUPPRESS)
    parser.add_argument("--gap", type=_fraction, default=GAP, help=argparse.SUPPRESS)
    parser.add_argument("--offset", type=_fraction, default=LOGO_OFFSET, help="how far the logo moves up and left, as a fraction of the side")
    parser.add_argument("-o", "--output", help="the badged PNG (default: SRC-<variant>.png beside SRC)")
    parser.add_argument("--variant", help="the name for the default output (default: the text, the icon's name, or badge)")
    parser.add_argument("--preview", help="also write the square and its circle crop side by side here")
    args = parser.parse_args()
    if args.tint and not args.icon:
        parser.error("--tint applies to --icon")
    return args


def _fraction(value: str) -> float:
    number = float(value)
    if not 0 <= number <= 1:
        raise argparse.ArgumentTypeError(f"{value} is not between 0 and 1")
    return number


def _default_output(src: Path, args: argparse.Namespace) -> Path:
    variant = args.variant or args.text or (Path(args.icon).stem if args.icon else "badge")
    slug = "".join(c if c.isalnum() else "-" for c in variant.lower()).strip("-") or "badge"
    return src.with_name(f"{src.stem}-{slug}.png")


def _imagemagick() -> str:
    for name in ("magick", "convert"):
        if shutil.which(name):
            return name
    _fail("ImageMagick isn't on PATH (brew install imagemagick, or apt-get install imagemagick)")


def _default_font() -> str:
    """A bold sans font file from fontconfig; ImageMagick's own font list is often empty."""
    if shutil.which("fc-match"):
        found = subprocess.run(["fc-match", "-f", "%{file}", "sans:bold"], capture_output=True, text=True)
        if found.returncode == 0 and Path(found.stdout.strip()).is_file():
            return found.stdout.strip()
    _fail("no font found for --text (fc-match isn't on PATH); pass --font FILE")


def _read(path: Path, size: int | None) -> list[str]:
    if not path.exists():
        _fail(f"{path} doesn't exist")
    args = ["-background", "none"]
    if path.suffix.lower() == ".svg":
        args += ["-density", "1200"]
    args.append(str(path))
    if size:
        args += ["-resize", f"{size}x{size}"]
    return args


def _background(magick: str, image: Path) -> str | None:
    """The colour an opaque logo sits on, from its corners; None when a corner is transparent."""
    side = int(_query(magick, image, "%w")) - 1
    corners = [(0, 0), (side, 0), (0, side), (side, side)]
    if any(float(_query(magick, image, f"%[fx:p{{{x},{y}}}.a]")) < 1 for x, y in corners):
        return None
    return "#" + _query(magick, image, "%[hex:p{0,0}]")[:6].lower()


def _place_logo(magick: str, src: Path, out: Path, g: Geometry) -> None:
    """The logo, scaled and moved up-left on a transparent canvas, with the badge's ring cut out."""
    scaled = max(1, round(g.side * g.logo_scale))
    corner = round((g.side - scaled) / 2 - g.offset)
    _run(
        magick, "-size", f"{g.side}x{g.side}", "xc:none",
        "(", str(src), "-resize", f"{scaled}x{scaled}", ")",
        "-geometry", f"{corner:+d}{corner:+d}", "-composite",
        "(", *_disk(g.side, g.centre, g.knockout_radius, "black"), ")",
        "-compose", "DstOut", "-composite",
        f"PNG32:{out}",
    )


def _draw_badge(magick: str, out: Path, g: Geometry, args: argparse.Namespace) -> None:
    """The filled circle with its icon or text centred, on a transparent canvas."""
    diameter = 2 * g.radius
    content: list[str] = []
    if args.icon:
        box = max(1, round(diameter * args.icon_scale))
        tint = ["-fill", args.tint, "-colorize", "100"] if args.tint else []
        content = [*_read(Path(args.icon), None), "-resize", f"{box}x{box}", *tint]
    elif args.text:
        width, height = (max(1, round(diameter * f)) for f in TEXT_BOX)
        content = [
            "-background", "none", "-fill", args.text_color, "-font", args.font or _default_font(),
            "-size", f"{width}x{height}", "-gravity", "center", f"caption:{_literal(args.text)}",
        ]
    layers = ["(", *_disk(g.side, g.centre, g.radius, args.fill), ")"]
    if content:
        shift = round(g.centre - g.side / 2)
        layers += ["(", *content, ")", "-gravity", "center", "-geometry", f"{shift:+d}{shift:+d}", "-composite"]
    _run(magick, *layers, f"PNG32:{out}")


def _compose(magick: str, logo: Path, badge: Path, background: str | None, out: Path) -> None:
    flatten = ["-background", background, "-flatten"] if background else []
    _run(magick, str(logo), str(badge), "-compose", "Over", "-composite", *flatten, f"PNG32:{out}")


def _outside_circle_pct(magick: str, image: Path, background: str | None, work: Path) -> float:
    """Percent of the logo's foreground pixels a circular crop would cut off."""
    side = int(_query(magick, image, "%w"))
    foreground = work / "foreground.png"
    clear = ["-fuzz", CORNER_FUZZ, "-transparent", background] if background else []
    _run(magick, str(image), *clear, "-alpha", "extract", str(foreground))
    total = float(_query(magick, foreground, "%[fx:mean]"))
    if total == 0:
        return 0.0
    outside = _run(
        magick, str(foreground),
        "(", "-size", f"{side}x{side}", "xc:white", "-fill", "black",
        "-draw", f"circle {_px(side / 2)},{_px(side / 2)} {_px(side / 2)},{_px(0)}", ")",
        "-compose", "Multiply", "-composite", "-format", "%[fx:mean]", "info:",
    )
    return round(100 * float(outside) / total, 2)


def _preview(magick: str, icon: Path, out: Path, side: int) -> None:
    half = side / 2
    tile = ["-resize", f"{PREVIEW_SIDE}x{PREVIEW_SIDE}"]
    _run(
        magick,
        "(", "-size", f"{PREVIEW_SIDE}x{PREVIEW_SIDE}", "pattern:checkerboard", "(", str(icon), *tile, ")",
        "-compose", "Over", "-composite", ")",
        "(", "-size", f"{PREVIEW_SIDE}x{PREVIEW_SIDE}", "pattern:checkerboard",
        "(", str(icon), "(", *_disk(side, half, half, "white"), ")", "-compose", "DstIn", "-composite", *tile, ")",
        "-compose", "Over", "-composite", ")",
        "-background", "white", "-splice", f"{PREVIEW_GUTTER}x0", "+append", "-chop", f"{PREVIEW_GUTTER}x0",
        str(out),
    )


def _disk(side: int, centre: float, radius: float, fill: str) -> list[str]:
    """A filled circle on a transparent canvas; ImageMagick puts pixel centres on whole numbers."""
    c = _px(centre)
    return ["-size", f"{side}x{side}", "xc:none", "-fill", fill, "-draw", f"circle {c},{c} {c},{_px(centre - radius)}"]


def _literal(text: str) -> str:
    """Text ImageMagick draws as written: % starts an escape, and a leading @ reads a file."""
    escaped = text.replace("%", "%%")
    return "\\" + escaped if escaped.startswith("@") else escaped


def _px(value: float) -> str:
    return f"{value - 0.5:.3f}"


def _query(magick: str, image: Path, fmt: str) -> str:
    return _run(magick, str(image), "-format", fmt, "info:")


def _run(magick: str, *args: str) -> str:
    result = subprocess.run([magick, *args], capture_output=True, text=True)
    if result.returncode != 0:
        _fail(f"{magick} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def _fail(message: str) -> None:
    print(f"badge.py: {message}", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    sys.exit(main())
