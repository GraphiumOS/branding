#!/usr/bin/env python3
"""Draws the GraphiumOS boot animation (a swallowtail butterfly) into bootanimation/<size>.zip.

Run from anywhere: python3 generate_bootanimation.py. Needs Pillow.
"""
import io
import math
import pathlib
import zipfile

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent
FONT = ROOT.parent / "external/roboto-fonts/RobotoStatic-Regular.ttf"
SIZES = (1080, 1280, 1344, 1440, 1600)
FPS = 60
INTRO, LOOP, OUTRO = 96, 120, 30
TOP_COLOR, BOTTOM_COLOR = (90, 190, 255), (120, 230, 150)
SCALE = 2  # supersampling

# Right half of the butterfly on a 1000 x 1000 canvas, as cubic Bezier segments.
FOREWING = [
    ((508, 420), (560, 300), (690, 180), (810, 190)),
    ((810, 190), (850, 195), (835, 260), (790, 340)),
    ((790, 340), (730, 440), (620, 455), (508, 455)),
]
HINDWING = [
    ((508, 470), (600, 465), (720, 480), (715, 555)),
    ((715, 555), (712, 600), (665, 615), (650, 640)),
    ((650, 640), (665, 690), (700, 730), (672, 742)),  # swallow tail
    ((672, 742), (640, 752), (620, 690), (600, 655)),
    ((600, 655), (545, 650), (515, 570), (508, 500)),
]


def bezier(segments, steps=60):
    points = []
    for p0, p1, p2, p3 in segments:
        for i in range(steps):
            t = i / steps
            u = 1 - t
            points.append(tuple(
                u**3 * p0[k] + 3 * u * u * t * p1[k] + 3 * u * t * t * p2[k] + t**3 * p3[k]
                for k in (0, 1)))
    points.append(segments[-1][3])
    return points


WINGS = [bezier(FOREWING), bezier(HINDWING)]


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * t * (t * (t * 6 - 15) + 10)


def gradient(size):
    column = Image.new("RGB", (1, size))
    for y in range(size):
        t = ease((y / size - 0.2) / 0.55)
        column.putpixel((0, y), tuple(
            round(a + (b - a) * t) for a, b in zip(TOP_COLOR, BOTTOM_COLOR)))
    return column.resize((size, size))


def frame(size, color, font, trace=1.0, fill=1.0, spread=1.0, word=1.0, alpha=1.0):
    big = size * SCALE
    unit = big / 1000
    mask = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(mask)

    def place(point, side):
        x = 500 + side * (point[0] - 500) * spread
        return (x * unit, point[1] * unit)

    for side in (1, -1):
        for wing in WINGS:
            points = [place(p, side) for p in wing]
            if fill > 0:
                draw.polygon(points, fill=round(210 * fill))
            count = int(len(points) * trace)
            if count > 1:
                draw.line(points[:count], fill=255, width=round(7 * unit), joint="curve")
    if trace > 0:
        shade = round(255 * min(1.0, trace * 3))
        draw.rounded_rectangle(
            [492 * unit, 390 * unit, 508 * unit, 590 * unit], radius=8 * unit, fill=shade)
        for side in (1, -1):
            tip = (500 + side * 62) * unit, 320 * unit
            draw.line([(500 * unit, 395 * unit), tip], fill=shade, width=round(5 * unit))
            r = 9 * unit
            draw.ellipse([tip[0] - r, tip[1] - r, tip[0] + r, tip[1] + r], fill=shade)

    mask = mask.resize((size, size), Image.LANCZOS)
    image = Image.new("RGB", (size, size), "black")
    image.paste(color, (0, 0), mask)
    if word > 0:
        text = ImageDraw.Draw(image)
        level = round(240 * word)
        text.text((size / 2, size * 0.85), "GraphiumOS", font=font, anchor="mm",
                  fill=(level, level, level))
    if alpha < 1:
        image = ImageChops.multiply(image, Image.new("RGB", image.size, (round(255 * alpha),) * 3))
    return image


def png(image):
    out = io.BytesIO()
    image.quantize(colors=128, dither=Image.Dither.NONE).save(out, "PNG", optimize=True)
    return out.getvalue()


def build(size):
    color = gradient(size)
    font = ImageFont.truetype(str(FONT), round(size * 0.085))
    parts = [
        [frame(size, color, font,
               trace=ease(i / 60), fill=ease((i - 45) / 35), word=ease((i - 55) / 40))
         for i in range(INTRO)],
        # One slow wing beat; it ends where it starts.
        [frame(size, color, font,
               spread=1 - 0.14 * (1 - math.cos(2 * math.pi * i / LOOP)) / 2)
         for i in range(LOOP)],
        [frame(size, color, font, alpha=1 - ease((i + 1) / OUTRO)) for i in range(OUTRO)],
    ]
    desc = (f"{size} {size} {FPS}\n"
            "c 1 0 part0 #000000\n"
            "p 0 0 part1 #000000\n"
            "c 1 0 part2 #000000\n")
    # bootanimation only reads zips whose entries are stored, not compressed.
    with zipfile.ZipFile(ROOT / "bootanimation" / f"{size}.zip", "w", zipfile.ZIP_STORED) as z:
        z.writestr("desc.txt", desc)
        for index, frames in enumerate(parts):
            for number, image in enumerate(frames):
                z.writestr(f"part{index}/{number:05d}.png", png(image))
    return parts


if __name__ == "__main__":
    for size in SIZES:
        build(size)
        print("built", size)
