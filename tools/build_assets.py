"""Builds the README images from the art and data of the site repository.

Usage: python tools/build_assets.py [path-to-rKzenta.github.io]

The site repository is only read. Every raster is embedded into its SVG as base64 (GitHub serves README images
through <img>, so an SVG cannot load external files), and titles are drawn as paths from the site's pixel font.
"""

import base64
import io
import json
import random
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "rKzenta.github.io"
ART = SITE / "public" / "art"
ASSETS = ROOT / "assets"

PINK, VIOLET, CYAN, AMBER = "#ff5fb8", "#c084fc", "#22d3ee", "#fbbf24"
INK, TEXT, BG = "#ffd6ec", "#f4dcea", "#0a0510"
MONO = "'Cascadia Mono','Cascadia Code',Consolas,'SFMono-Regular',Menlo,monospace"


def source(name):
    return (SITE / "src" / name).read_text(encoding="utf-8")


def load(name):
    return Image.open(ART / name).convert("RGBA")


GLYPHS = dict(
    (m.group(1) or m.group(2), m.group(3).split())
    for m in re.finditer(r'(?:"(.)"|\b([A-Za-z])): "([01 ]{41})"', source("bar/pixelFont.ts"))
)


def text_width(text, size):
    return (len(text) * 6 - 1) * size


def pixel_text(text, x, y, size, color, anchor="start", extra=""):
    """`text` in the 5x7 pixel font as one path, its top-left (or top-center) at (x, y)."""
    if anchor == "middle":
        x -= text_width(text, size) / 2
    path = []
    for i, ch in enumerate(text):
        rows = GLYPHS.get(ch) or GLYPHS.get(ch.upper()) or []
        for gy, row in enumerate(rows):
            for m in re.finditer("1+", row):
                length = len(m.group()) * size
                path.append(f"M{x + (i * 6 + m.start()) * size:g} {y + gy * size:g}h{length:g}v{size:g}h-{length:g}z")
    return f'<path fill="{color}" {extra} d="{"".join(path)}"/>'


def image(img, x, y, w=None, h=None, colors=0, extra=""):
    """An <image> with the picture embedded; `colors` quantizes opaque art to keep the file small."""
    if colors:
        img = img.convert("RGB").quantize(colors, dither=Image.Dither.NONE)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    data = base64.b64encode(buf.getvalue()).decode()
    return (
        f'<image x="{x:g}" y="{y:g}" width="{w or img.width:g}" height="{h or img.height:g}" '
        f'preserveAspectRatio="none" {extra} href="data:image/png;base64,{data}"/>'
    )


GLOW = (
    '<filter id="glow" x="-30%" y="-80%" width="160%" height="260%"><feGaussianBlur in="SourceAlpha" '
    'stdDeviation="{0}" result="b"/><feFlood flood-color="#ff5fb8"/><feComposite in2="b" operator="in" result="g"/>'
    '<feMerge><feMergeNode in="g"/><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
)

# Animations are CSS so that reduced motion can switch all of them off.
STYLE = """<style>
.pix{image-rendering:pixelated}
.rain{animation:fall linear infinite}
.flicker{animation:flicker 4.3s steps(1) infinite}
.blink{animation:blink 1.6s steps(1) infinite}
.pulse{animation:pulse 3.2s ease-in-out infinite}
@keyframes fall{from{transform:translate(0,0)}to{transform:translate(-24px,200px)}}
@keyframes flicker{0%,70%,74%,100%{opacity:1}72%{opacity:.35}}
@keyframes blink{0%,55%{opacity:1}56%,100%{opacity:.25}}
@keyframes pulse{0%,100%{opacity:.75}50%{opacity:1}}
@media (prefers-reduced-motion:reduce){.rain,.flicker,.blink,.pulse{animation:none}}
</style>"""


# The dialog box's frame stands 20 px inside its 1200 px picture; every other framed picture lines up with it.
PAGE_W, MARGIN = 1200, 20


def on_grid(width):
    """The scale and transform that put a picture `width` wide between the dialog box's edges."""
    scale = (PAGE_W - 2 * MARGIN) / width
    return scale, f"translate({MARGIN} 0) scale({scale:.6f})"


def svg(width, height, label, body, glow=4, radius=16, grid=True):
    scale, transform = on_grid(width) if grid else (1, "")
    outer_w, outer_h = PAGE_W if grid else width, round(height * scale, 2)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{outer_w}" height="{outer_h:g}" viewBox="0 0 {outer_w} {outer_h:g}" '
        f'role="img" aria-label="{escape(label, {chr(34): "&quot;"})}">{STYLE}<defs>{GLOW.format(glow)}'
        f'<clipPath id="frame"><rect width="{width}" height="{height}" rx="{radius}"/></clipPath></defs>'
        f'<g transform="{transform}"><g clip-path="url(#frame)">{body}</g></g></svg>\n'
    )


def rain(width, height, count, seed):
    """Falling streaks in a tile of 200 px, repeated down the picture so the loop is seamless."""
    rnd = random.Random(seed)
    out = []
    for speed, opacity, share in ((0.9, 0.35, 0.6), (0.6, 0.6, 0.4)):
        drops = []
        for _ in range(int(count * share)):
            x, y, length = rnd.randrange(0, width + 60), rnd.randrange(0, 200), rnd.choice((5, 7, 10))
            for row in range(-1, height // 200 + 1):
                drops.append(f"M{x} {y + row * 200}l{-length * 0.12:.1f} {length}")
        out.append(
            f'<path class="rain" style="animation-duration:{speed}s" stroke="#b9c6ff" stroke-opacity="{opacity}" '
            f'stroke-width="1" fill="none" d="{"".join(drops)}"/>'
        )
    return "".join(out)


def street(width, height):
    """The three street layers composed on the art grid."""
    out = load("street-far.png")
    out.alpha_composite(load("street-mid.png"))
    out.alpha_composite(load("street-near.png"))
    return out


def banner():
    # A 972x324 window of the 1152x384 street: she leans on the railing, the bar's door is on the right.
    left, top, width, height = 110, 40, 972, 324
    back = street(1152, 384).crop((left, top, left + width, top + height))
    she = load("bartender-railing.png")
    w, h = she.width / 2, she.height / 2
    body = [image(back, 0, 0, colors=96, extra='class="pix"')]
    body.append(image(she, 476 - w / 2, 316 - top - h, w, h))
    # the neon name on the blank board over the door
    sign_x = 0.816 * 1152 - left + 0.155 * 1152 / 2
    body.append(
        f'<g class="flicker" filter="url(#glow)">{pixel_text("BAR", sign_x, 0.135 * 384 - top + 12, 3, INK, "middle")}</g>'
    )
    body.append(
        '<linearGradient id="shade" x1="0" x2="1"><stop offset="0" stop-color="#05030a" stop-opacity="0.85"/>'
        '<stop offset="0.62" stop-color="#05030a" stop-opacity="0.45"/><stop offset="1" stop-color="#05030a" '
        'stop-opacity="0"/></linearGradient><rect width="560" height="180" fill="url(#shade)"/>'
    )
    body.append(pixel_text("ALEX SEMACHKIN", 36, 26, 2, VIOLET))
    body.append(f'<g filter="url(#glow)">{pixel_text("rKzenta", 36, 52, 8, INK)}</g>')
    body.append(pixel_text(".NET DEVELOPER", 36, 124, 3, TEXT))
    body.append(pixel_text("FROM UKRAINE", 36, 156, 2, TEXT))
    body.append(rain(width, height, 110, 1))
    label = "rKzenta: Alex Semachkin, .NET developer from Ukraine"
    return svg(width, height, label, "".join(body))


def sprite(atlas, prop):
    return atlas.crop((prop["sx"], prop["sy"], prop["sx"] + prop["w"], prop["sy"] + prop["h"]))


def bar_wall():
    """The bar as the site draws it: the street in the window, the wall, its props, bottles, her and the counter."""
    wall = Image.new("RGBA", (512, 341), "#020211")
    view_h = round((0.557 - 0.173) * 341 * 0.7) + 8
    view = street(1152, 384).resize((view_h * 3, view_h), Image.NEAREST)
    sill = round(0.557 * 341)
    wall.alpha_composite(view.crop((round(380 * view_h / 384), 0, round(380 * view_h / 384) + 100, view_h)), (10, sill - view_h))
    wall.alpha_composite(load("bar-plate.png"))

    atlas = load("bar-props.png")
    props = []
    for line in source("data/barLayers.ts").splitlines():
        head = re.search(r'\{ id: "([\w-]+)", x: (\d+), y: (\d+), w: (\d+), h: (\d+), sx: (\d+), sy: (\d+), z: (\d+)', line)
        if head:
            keys = ("x", "y", "w", "h", "sx", "sy", "z")
            props.append(dict(zip(keys, map(int, head.groups()[1:])), id=head[1]))
    for prop in sorted(props, key=lambda p: p["z"]):
        if not prop["id"].startswith("bottles-"):
            wall.alpha_composite(sprite(atlas, prop), (prop["x"], prop["y"]))

    for row, plank in zip(shelves(), (95, 217)):
        bottles = [load(f"sprites/bottles/{skill['id']}.png") for skill in row]
        gap = (404 - 250 - sum(b.width for b in bottles)) / (len(bottles) + 1)
        x = 250 + gap
        for bottle in bottles:
            wall.alpha_composite(bottle, (round(x), plank - bottle.height))
            x += bottle.width + gap

    # the display shelf: the signature first, then the decor cocktails
    for i, name in enumerate(("signature", "negroni", "mojito", "margarita", "oldfashioned")):
        glass = load(f"sprites/showpieces/{name}.png")
        center = (0.485 + (i + 0.5) * (0.795 - 0.485) / 5) * 512
        wall.alpha_composite(glass, (round(center - glass.width / 2), round(0.442 * 341) - glass.height))
    return wall


def screens(s):
    """What code draws on the site: the chalkboard's word and glass, and the shift log on the TV (grid of scale `s`)."""
    out = []
    cx = 465.5 * s
    for text, y in (("SIGNATURE", 122), ("DOCK FLIGHT", 132)):
        out.append(pixel_text(text, cx, y * s, 1.5, "#e9dcff", "middle"))
    out.append(
        f'<path stroke="#e9dcff" stroke-width="2" fill="none" d="M{cx - 14} {144 * s}h28l-14 14zM{cx} {144 * s + 14}v12'
        f'm-9 0h18"/>'
    )
    # the TV hangs at an angle: a skewed grid of the last weeks of contributions
    days = json.loads(source("data/contributions.json"))["days"][-18 * 7 :]
    colors = ("#22102c", "#6b2a7a", "#a3246e", "#e0428f", PINK)
    corners = [(x * 5.12 * s, y * 3.41 * s) for x, y in ((82.6, 11.7), (96.6, 8.5), (98, 23.3), (84, 25.3))]
    (x0, y0), (x1, y1), _, (x3, y3) = corners
    out.append(
        f'<g transform="matrix({(x1 - x0) / 120:.3f} {(y1 - y0) / 120:.3f} {(x3 - x0) / 80:.3f} '
        f'{(y3 - y0) / 80:.3f} {x0:.1f} {y0:.1f})">{pixel_text("SHIFT LOG", 60, 12, 1.5, INK, "middle")}'
    )
    for i, (_, level) in enumerate(days):
        out.append(f'<rect x="{6 + i // 7 * 6}" y="{32 + i % 7 * 6}" width="4" height="4" fill="{colors[level]}"/>')
    out.append("</g>")
    return "".join(out)


def visit():
    left, top, width, height = 0, 24, 512, 256
    wall = bar_wall()
    she = load("bartender/idle.png")
    counter = load("bar-counter.png")
    counter_top = 341 - counter.height

    s = 2  # the SVG grid is twice the wall's, so her sprite is embedded 1:1
    body = [f'<g transform="translate({-left * s} {-top * s})">']
    body.append(image(wall, 0, 0, 512 * s, 341 * s, colors=96, extra='class="pix"'))
    body.append(image(she, 177 * s - she.width / 2, 61 * s, extra='class="pix"'))
    body.append(screens(s))
    body.append(image(counter, 0, counter_top * s, 512 * s, counter.height * s, extra='class="pix"'))
    body.append("</g>")

    w, h = width * s, height * s
    body.append(
        '<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0a0510" '
        'stop-opacity="0"/><stop offset="0.55" stop-color="#0a0510" stop-opacity="0.9"/></linearGradient>'
        f'<rect y="{h - 190}" width="{w}" height="190" fill="url(#floor)"/>'
    )
    body.append(
        f'<g class="blink"><rect x="34" y="34" width="150" height="62" fill="{BG}" fill-opacity="0.85"/>'
        f'<g filter="url(#glow)"><rect x="34" y="34" width="150" height="62" fill="none" stroke="{CYAN}" '
        f'stroke-width="3"/>{pixel_text("OPEN", 109, 47, 5, "#d5fbff", "middle")}</g></g>'
    )
    body.append(f'<g filter="url(#glow)">{pixel_text("COME IN, THE BAR IS OPEN", w / 2, h - 116, 6, INK, "middle")}</g>')
    button = "▸ RKZENTA.GITHUB.IO"
    bw = text_width(button, 3) + 40
    body.append(
        f'<g class="pulse"><rect x="{(w - bw) / 2:g}" y="{h - 56}" width="{bw:g}" height="41" fill="{PINK}"/></g>'
        f'{pixel_text(button, w / 2, h - 46, 3, BG, "middle")}'
    )
    body.append(f'<rect x="1.5" y="1.5" width="{w - 3}" height="{h - 3}" rx="15" fill="none" stroke="{PINK}" stroke-width="3"/>')
    label = "Come in, the bar is open: visit rkzenta.github.io, where Vesper the bartender pours the projects"
    return svg(w, h, label, "".join(body))


def dialog():
    lines = [
        "Late one, huh? Welcome to rKzenta's. Grab a stool.",
        "The boss is Alex, a .NET developer: mostly backends and cryptography.",
        "Now and then rKzenta mixes something more hands-on: a desktop tool,",
        "a shell extension, a chat bot.",
    ]
    portrait = load("bartender-portrait.png")
    body = [
        f'<g shape-rendering="crispEdges"><rect x="20" y="46" width="1160" height="208" fill="{BG}"/>'
        f'<rect x="20" y="46" width="1160" height="208" fill="none" stroke="{PINK}" stroke-width="3" filter="url(#glow)"/>'
        '<rect x="30" y="56" width="1140" height="188" fill="none" stroke="#9d4edd" stroke-opacity="0.55" stroke-width="2"/>'
    ]
    for x, y in ((16, 42), (1174, 42), (16, 250), (1174, 250)):
        body.append(f'<rect x="{x}" y="{y}" width="10" height="10" fill="{PINK}"/>')
    body.append(f'<rect x="250" y="24" width="160" height="40" fill="{PINK}"/></g>')
    body.append(pixel_text("VESPER", 330, 34, 3, BG, "middle"))
    body.append(image(portrait, 48, 244 - portrait.height, extra='class="pix"'))
    body.append(f'<text x="1144" y="84" text-anchor="end" font-family="{MONO}" font-size="15" fill="#d8b4fe">// rKzenta\'s bar</text>')
    begin = 0.6
    for i, line in enumerate(lines):
        y, width, time = 114 + i * 36, len(line) * 11.5, len(line) * 0.025
        body.append(
            f'<clipPath id="l{i}"><rect x="245" y="{y - 26}" width="0" height="36"><animate attributeName="width" '
            f'from="0" to="{width + 10:g}" begin="{begin:.2f}s" dur="{time:.2f}s" fill="freeze"/></rect></clipPath>'
            f'<text x="250" y="{y}" clip-path="url(#l{i})" font-family="{MONO}" font-size="20" fill="{TEXT}" '
            f'textLength="{width:g}" lengthAdjust="spacingAndGlyphs">{escape(line)}</text>'
        )
        begin += time + 0.3
    body.append(
        f'<rect x="1126" y="222" width="12" height="12" fill="{PINK}" opacity="0"><animate attributeName="opacity" '
        f'values="0;1;1;0" keyTimes="0;0.01;0.5;0.51" begin="{begin:.2f}s" dur="1s" repeatCount="indefinite"/></rect>'
    )
    return svg(1200, 270, "Vesper, the bartender: " + " ".join(lines), "".join(body), radius=0, grid=False)


def skills():
    found = re.findall(
        r'id: "(\w+)", name: "([^"]+)", category: "(\w+)", abv: (\d+)', source("data/skills.ts")
    )
    return [{"id": i, "name": n, "category": c, "abv": int(a)} for i, n, c, a in found]


def shelves():
    """The two cabinet shelves, as the site orders them: 40% and up on top, strongest first, then by category."""
    order = ["language", "platform", "framework", "domain", "library", "tool"]
    ranked = sorted(skills(), key=lambda s: (-s["abv"], order.index(s["category"])))
    return [s for s in ranked if s["abv"] >= 40], [s for s in ranked if s["abv"] < 40]


def two_lines(name, limit=14):
    if len(name) <= limit:
        return [name]
    cut = name.rfind(" ", 0, limit + 1)
    return [name[:cut], name[cut + 1 :]]


def back_bar():
    width, height, cell, scale = 1200, 580, 144, 3
    body = [f'<rect width="{width}" height="{height}" fill="{BG}"/>']
    body.append(f'<g filter="url(#glow)">{pixel_text("THE BACK BAR", width / 2, 30, 5, INK, "middle")}</g>')
    for index, row in enumerate(shelves()):
        plank = 250 + index * 250
        x0 = (width - cell * len(row)) / 2
        for i, skill in enumerate(row):
            bottle = load(f"sprites/bottles/{skill['id']}.png")
            w, h = bottle.width * scale, bottle.height * scale
            cx = x0 + cell * i + cell / 2
            body.append(image(bottle, cx - w / 2, plank - h, w, h, extra='class="pix"'))
        body.append(
            f'<g shape-rendering="crispEdges"><rect x="24" y="{plank}" width="{width - 48}" height="10" fill="#4a2a2a"/>'
            f'<rect x="24" y="{plank}" width="{width - 48}" height="3" fill="{AMBER}" class="pulse" filter="url(#glow)"/></g>'
        )
        for i, skill in enumerate(row):
            cx = x0 + cell * i + cell / 2
            names = two_lines(skill["name"])
            for n, part in enumerate(names):
                body.append(
                    f'<text x="{cx:g}" y="{plank + 36 + n * 21}" text-anchor="middle" font-family="{MONO}" '
                    f'font-size="17" font-weight="700" fill="{TEXT}">{escape(part)}</text>'
                )
    body.append(f'<rect x="1.5" y="1.5" width="{width - 3}" height="{height - 3}" rx="15" fill="none" stroke="#2c1a40" stroke-width="3"/>')
    label = "The back bar, skills as bottles: " + ", ".join(s["name"] for row in shelves() for s in row)
    return svg(width, height, label, "".join(body))


# Each card is one picture cut in two: the body links to the repository, the right end to the project page.
PROJECTS = [
    {
        "slug": "neodock",
        "name": "NeoDock",
        "drink": "DOCK FLIGHT · HOUSE SIGNATURE",
        "glass": "signature",
        "text": [
            "A fast, lightweight dock launcher for Windows. Docks on any edge of any",
            "monitor, hover magnification, drag and drop, built-in updates.",
            "One NativeAOT executable: no .NET runtime to install.",
        ],
        "ingredients": ["csharp", "nativeaot", "avalonia", "win32"],
    },
]
CARD_W, CARD_H, CARD_CUT = 1200, 320, 900


def card_body(project):
    names = {s["id"]: s["name"] for s in skills()}
    out = [f'<rect width="{CARD_W}" height="{CARD_H}" fill="{BG}"/>']
    glass = load(f"sprites/showpieces/{project['glass']}.png")
    w, h = glass.width * 6, glass.height * 6
    out.append(image(glass, 105 - w / 2, 270 - h, w, h, extra='class="pix"'))
    out.append(f'<rect x="30" y="270" width="150" height="6" fill="{AMBER}" class="pulse" filter="url(#glow)"/>')
    out.append(pixel_text(project["drink"], 220, 32, 2, VIOLET))
    out.append(f'<g filter="url(#glow)">{pixel_text(project["name"].upper(), 220, 60, 6, INK)}</g>')
    for i, line in enumerate(project["text"]):
        out.append(
            f'<text x="220" y="{136 + i * 28}" font-family="{MONO}" font-size="18" fill="{TEXT}" '
            f'textLength="{len(line) * 9.2:g}" lengthAdjust="spacingAndGlyphs">{escape(line)}</text>'
        )
    x = 220
    for skill in project["ingredients"]:
        bottle = load(f"sprites/bottles/{skill}.png")
        out.append(image(bottle, x, 296 - bottle.height * 1.5, bottle.width * 1.5, bottle.height * 1.5, extra='class="pix"'))
        out.append(f'<text x="{x + 38}" y="276" font-family="{MONO}" font-size="16" fill="#d8b4fe">{names[skill]}</text>')
        x += 60 + len(names[skill]) * 10 + 20
    out.append(pixel_text("▸ GITHUB", CARD_CUT - 24 - text_width("▸ GITHUB", 2), 32, 2, "#a98aa4"))
    # the right end: the way to the project page
    mid = (CARD_CUT + CARD_W) / 2
    out.append(f'<path stroke="#2c1a40" stroke-width="3" stroke-dasharray="6 8" d="M{CARD_CUT + 2} 20V{CARD_H - 20}"/>')
    out.append(f'<g class="pulse"><rect x="{CARD_CUT + 40}" y="112" width="220" height="96" fill="{PINK}"/></g>')
    out.append(pixel_text("PROJECT", mid, 134, 3, BG, "middle"))
    out.append(pixel_text("PAGE ▸", mid, 167, 3, BG, "middle"))
    out.append(f'<rect x="1.5" y="1.5" width="{CARD_W - 3}" height="{CARD_H - 3}" rx="15" fill="none" stroke="{PINK}" stroke-width="3"/>')
    return "".join(out)


def slice_of(body, x, width, label):
    """A vertical slice of a card; slices keep one height when their README widths follow their own."""
    scale, transform = on_grid(CARD_W)
    height = round(CARD_H * scale, 2)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height:g}" viewBox="{x} 0 {width} {height:g}" '
        f'role="img" aria-label="{escape(label)}">{STYLE}<defs>{GLOW.format(4)}<clipPath id="frame">'
        f'<rect width="{CARD_W}" height="{CARD_H}" rx="16"/></clipPath></defs>'
        f'<g transform="{transform}"><g clip-path="url(#frame)">{body}</g></g></svg>\n'
    )


def cards():
    for project in PROJECTS:
        body = card_body(project)
        name = project["name"]
        yield f"card-{project['slug']}", slice_of(body, 0, CARD_CUT, f"{name} on GitHub")
        yield f"card-{project['slug']}-page", slice_of(body, CARD_CUT, CARD_W - CARD_CUT, f"{name} project page")


def main():
    built = [("banner", banner()), ("dialog", dialog()), ("visit", visit()), ("shelves", back_bar()), *cards()]
    for name, content in built:
        path = ASSETS / f"{name}.svg"
        path.write_text(content, encoding="utf-8", newline="\n")
        print(f"{path.name}: {path.stat().st_size // 1024} KB")
    assert len(skills()) == 16, f"expected 16 skills, found {len(skills())}"


if __name__ == "__main__":
    main()
