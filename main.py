#!/usr/bin/env python3
"""Night Shift Operator: retro-futuristic mission patch.

Draws one original 1024x1024 emblem programmatically with PIL:
a cream stitched patch ring carrying arc lettering, a mustard crescent
moon, and an orange robot operator head with a dark visor, headset,
antenna star, orbit swoosh and a chest clock reading 03:00.
Lettering is drawn from hand-defined stroke glyphs, so the result is
deterministic and needs no font file, no network and no input.
"""

import math
import os
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

SS = 3                      # supersample factor, downscaled at the end
W = 1024
S = W * SS
CX = CY = S // 2

INK = (6, 20, 38)
NAVY = (13, 43, 82)
NAVY_DEEP = (9, 30, 60)
TEAL = (34, 167, 160)
TEAL_DARK = (16, 96, 104)
CREAM = (246, 234, 210)
ORANGE = (232, 106, 44)
MUSTARD = (242, 177, 52)
RED = (201, 58, 43)


def p(x, y):
    """Design-space (1024) point -> supersampled point."""
    return (x * SS, y * SS)


def box(x0, y0, x1, y1):
    return [x0 * SS, y0 * SS, x1 * SS, y1 * SS]


# ---------------------------------------------------------------- glyphs
# Stroke glyphs on a 0.72 x 1.0 box, y growing downward.  Each glyph is a
# list of polylines; "O"/"0" are generated ellipses, "."/":" are dots.
def _ellipse(cx=0.36, cy=0.5, rx=0.34, ry=0.5, n=28):
    return [[(cx + rx * math.cos(2 * math.pi * i / n),
              cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]]


GLYPHS = {
    "A": [[(0, 1), (0.36, 0), (0.72, 1)], [(0.17, 0.66), (0.55, 0.66)]],
    "E": [[(0.66, 0), (0, 0), (0, 1), (0.66, 1)], [(0, 0.5), (0.52, 0.5)]],
    "F": [[(0.66, 0), (0, 0), (0, 1)], [(0, 0.48), (0.52, 0.48)]],
    "G": [[(0.70, 0.26), (0.52, 0.05), (0.24, 0), (0.06, 0.18), (0, 0.5),
           (0.06, 0.82), (0.26, 1), (0.56, 1), (0.72, 0.86), (0.72, 0.56),
           (0.44, 0.56)]],
    "H": [[(0, 0), (0, 1)], [(0.72, 0), (0.72, 1)], [(0, 0.5), (0.72, 0.5)]],
    "I": [[(0.36, 0), (0.36, 1)], [(0.08, 0), (0.64, 0)],
          [(0.08, 1), (0.64, 1)]],
    "M": [[(0, 1), (0, 0), (0.36, 0.56), (0.72, 0), (0.72, 1)]],
    "N": [[(0, 1), (0, 0), (0.72, 1), (0.72, 0)]],
    "O": _ellipse(),
    "P": [[(0, 1), (0, 0), (0.48, 0), (0.68, 0.14), (0.68, 0.38),
           (0.48, 0.53), (0, 0.53)]],
    "R": [[(0, 1), (0, 0), (0.48, 0), (0.68, 0.14), (0.68, 0.38),
           (0.48, 0.53), (0, 0.53)], [(0.36, 0.53), (0.72, 1)]],
    "S": [[(0.68, 0.18), (0.48, 0), (0.20, 0.01), (0.03, 0.20),
           (0.09, 0.42), (0.36, 0.52), (0.63, 0.60), (0.69, 0.82),
           (0.52, 1), (0.22, 1), (0.03, 0.86)]],
    "T": [[(0, 0), (0.72, 0)], [(0.36, 0), (0.36, 1)]],
    "U": [[(0, 0), (0, 0.74), (0.16, 0.97), (0.56, 0.97), (0.72, 0.74),
           (0.72, 0)]],
    "0": _ellipse(rx=0.30),
    "3": [[(0.08, 0.10), (0.34, 0), (0.58, 0.08), (0.62, 0.30),
           (0.40, 0.48), (0.62, 0.58), (0.64, 0.84), (0.42, 1),
           (0.10, 0.92)]],
    " ": [],
}
DOTS = {":": [(0.36, 0.28), (0.36, 0.72)], ".": [(0.36, 0.92)],
        "*": [(0.36, 0.5)]}


def draw_glyph(d, ch, cx, cy, size, rot_deg, colour, weight=0.17):
    """Draw one glyph centred at design (cx, cy), cap-height `size`."""
    rot = math.radians(rot_deg)
    cosr, sinr = math.cos(rot), math.sin(rot)

    def tx(gx, gy):
        lx, ly = (gx - 0.36) * size, (gy - 0.5) * size
        return p(cx + lx * cosr - ly * sinr, cy + lx * sinr + ly * cosr)

    w = max(2, int(weight * size * SS))
    for line in GLYPHS.get(ch, []):
        pts = [tx(x, y) for x, y in line]
        d.line(pts, fill=colour, width=w, joint="curve")
        for pt in (pts[0], pts[-1]):
            d.ellipse([pt[0] - w / 2, pt[1] - w / 2,
                       pt[0] + w / 2, pt[1] + w / 2], fill=colour)
    for gx, gy in DOTS.get(ch, []):
        x, y = tx(gx, gy)
        r = w * 0.62
        d.ellipse([x - r, y - r, x + r, y + r], fill=colour)


def arc_text(d, text, radius, size, centre_deg, spread_deg, colour,
             flip=False):
    """Lettering along a circle.  Top arc: tops point outward.
    Bottom arc (flip): tops point to the centre, still reading L->R."""
    n = len(text)
    for i, ch in enumerate(text):
        t = 0 if n == 1 else i / (n - 1) - 0.5
        if flip:
            # bottom arc, letters kept readable: they lean with the
            # smile of the arc instead of turning upside down
            ang = centre_deg - t * spread_deg
            rot = (centre_deg - ang) * 0.85
        else:
            ang = centre_deg + t * spread_deg
            rot = ang + 90
        a = math.radians(ang)
        draw_glyph(d, ch, 512 + radius * math.cos(a),
                   512 + radius * math.sin(a), size, rot, colour)


def straight_text(d, text, cx, cy, size, colour, tracking=0.92):
    adv = size * tracking
    x = cx - adv * (len(text) - 1) / 2
    for ch in text:
        draw_glyph(d, ch, x, cy, size, 0, colour)
        x += adv


def sparkle(d, cx, cy, r, colour):
    pts = []
    for i in range(8):
        ang = math.pi / 4 * i - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.30
        pts.append(p(cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=colour)


def disc(d, cx, cy, r, fill=None, outline=None, width=1):
    d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=fill,
              outline=outline, width=int(width * SS))


def build():
    img = Image.new("RGB", (S, S), INK)
    d = ImageDraw.Draw(img, "RGBA")

    # backdrop stars outside the patch
    for i in range(90):
        x = (i * 173 + 61) % 1024
        y = (i * 389 + 97) % 1024
        if math.hypot(x - 512, y - 512) > 505:
            r = 2.2 if i % 3 else 3.4
            disc(d, x, y, r, fill=(246, 234, 210, 110))

    # ---- patch body: cream rim, navy lettering band, inner disc
    disc(d, 512, 512, 500, fill=CREAM)
    disc(d, 512, 512, 484, fill=NAVY_DEEP)
    # stitch dashes on the cream rim
    for i in range(72):
        a = 2 * math.pi * i / 72
        x1, y1 = 512 + 488 * math.cos(a), 512 + 488 * math.sin(a)
        a2 = a + 0.045
        x2, y2 = 512 + 488 * math.cos(a2), 512 + 488 * math.sin(a2)
        d.line([p(x1, y1), p(x2, y2)], fill=RED, width=int(5 * SS))
    disc(d, 512, 512, 372, fill=ORANGE)
    disc(d, 512, 512, 360, fill=NAVY)

    # sunburst wedges inside the disc (screen-print rays)
    for i in range(24):
        if i % 2:
            continue
        a0 = 2 * math.pi * i / 24
        a1 = 2 * math.pi * (i + 1) / 24
        pts = [p(512, 512)]
        for a in (a0, (a0 + a1) / 2, a1):
            pts.append(p(512 + 360 * math.cos(a), 512 + 360 * math.sin(a)))
        d.polygon(pts, fill=(20, 62, 110, 255))
    disc(d, 512, 512, 360, outline=CREAM, width=4)

    # halftone dots low in the disc
    for row in range(7):
        for col in range(26):
            x = 212 + col * 24 + (12 if row % 2 else 0)
            y = 690 + row * 24
            if math.hypot(x - 512, y - 512) < 348:
                disc(d, x, y, 4.5, fill=(34, 167, 160, 90))

    # ---- crescent moon behind the operator
    moon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    md = ImageDraw.Draw(moon)
    disc(md, 415, 445, 215, fill=MUSTARD + (255,))
    disc(md, 492, 398, 188, fill=(0, 0, 0, 0))
    # punch the bite out with a mask instead of painting over
    bite = Image.new("L", (S, S), 0)
    bd = ImageDraw.Draw(bite)
    disc(bd, 492, 398, 188, fill=255)
    alpha = moon.split()[3]
    from PIL import ImageChops
    moon.putalpha(ImageChops.subtract(alpha, bite))
    img.paste(moon, (0, 0), moon)
    d = ImageDraw.Draw(img, "RGBA")

    # stars in the disc
    sparkle(d, 268, 300, 26, CREAM)
    sparkle(d, 760, 268, 20, MUSTARD)
    sparkle(d, 806, 470, 15, CREAM)
    sparkle(d, 238, 560, 15, TEAL)
    for x, y, r in [(330, 215, 5), (690, 205, 5), (820, 360, 5),
                    (205, 430, 5), (745, 640, 5)]:
        disc(d, x, y, r, fill=CREAM)

    # orbit ring behind the operator (front arc is redrawn later)
    orbit = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    od = ImageDraw.Draw(orbit)
    od.ellipse(box(512 - 332, 478 - 120, 512 + 332, 478 + 120),
               outline=MUSTARD + (255,), width=int(13 * SS))
    orbit = orbit.rotate(16, resample=Image.BICUBIC,
                         center=(CX, int(478 * SS)))
    img.paste(orbit, (0, 0), orbit)
    d = ImageDraw.Draw(img, "RGBA")

    # ---- robot operator
    # body / suit
    d.polygon([p(452, 598), p(652, 598), p(700, 758), p(404, 758)],
              fill=TEAL_DARK)
    d.polygon([p(452, 598), p(652, 598), p(668, 668), p(436, 668)],
              fill=TEAL)
    # chest clock: 03:00, clear of the banner below
    disc(d, 552, 662, 40, fill=CREAM)
    disc(d, 552, 662, 40, outline=INK, width=6)
    d.line([p(552, 662), p(552, 634)], fill=INK, width=int(8 * SS))
    d.line([p(552, 662), p(578, 662)], fill=RED, width=int(8 * SS))
    disc(d, 552, 662, 7, fill=INK)
    # suit buttons
    disc(d, 466, 676, 10, fill=MUSTARD)
    disc(d, 638, 676, 10, fill=ORANGE)

    # headset ear cups
    d.rounded_rectangle(box(368, 420, 428, 560), radius=int(28 * SS),
                        fill=TEAL)
    d.rounded_rectangle(box(676, 420, 736, 560), radius=int(28 * SS),
                        fill=TEAL)
    disc(d, 398, 490, 17, fill=NAVY_DEEP)
    disc(d, 706, 490, 17, fill=NAVY_DEEP)

    # head shell
    d.rounded_rectangle(box(402, 292, 702, 612), radius=int(96 * SS),
                        fill=ORANGE)
    d.rounded_rectangle(box(402, 292, 702, 612), radius=int(96 * SS),
                        outline=INK, width=int(7 * SS))
    # cream forehead panel with rivets, like a riveted mission helmet
    d.rounded_rectangle(box(442, 310, 662, 358), radius=int(24 * SS),
                        fill=CREAM)
    disc(d, 466, 334, 8, fill=RED)
    disc(d, 638, 334, 8, fill=RED)
    straight_text(d, "AI", 552, 335, 34, NAVY_DEEP, tracking=0.85)
    # visor face
    d.rounded_rectangle(box(442, 372, 662, 562), radius=int(72 * SS),
                        fill=INK)
    # eyes: two glowing teal pills, wide awake
    d.rounded_rectangle(box(478, 438, 524, 500), radius=int(23 * SS),
                        fill=TEAL)
    d.rounded_rectangle(box(580, 438, 626, 500), radius=int(23 * SS),
                        fill=TEAL)
    disc(d, 494, 456, 8, fill=CREAM)
    disc(d, 596, 456, 8, fill=CREAM)
    # mouth: calm operator smile
    d.arc(box(512, 478, 592, 548), start=25, end=155, fill=CREAM,
          width=int(10 * SS))
    # cheeks
    disc(d, 472, 530, 13, fill=(242, 177, 52, 200))
    disc(d, 632, 530, 13, fill=(242, 177, 52, 200))

    # headset mic boom, drawn over the shell to the mouth
    d.line([p(710, 548), p(652, 592), p(596, 594)], fill=CREAM,
           width=int(11 * SS), joint="curve")
    disc(d, 588, 594, 13, fill=RED)
    disc(d, 588, 594, 13, outline=INK, width=4)

    # antenna + star
    d.line([p(552, 296), p(552, 222)], fill=CREAM, width=int(14 * SS))
    sparkle(d, 552, 196, 46, MUSTARD)
    disc(d, 552, 196, 11, fill=RED)

    # front arc of the orbit, crossing in front of the suit
    front = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fd = ImageDraw.Draw(front)
    fd.ellipse(box(512 - 332, 478 - 120, 512 + 332, 478 + 120),
               outline=MUSTARD + (255,), width=int(13 * SS))
    front = front.rotate(16, resample=Image.BICUBIC,
                         center=(CX, int(478 * SS)))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rectangle([0, int(578 * SS), S, S], fill=255)
    from PIL import ImageChops as _IC
    front.putalpha(_IC.multiply(front.split()[3], mask))
    img.paste(front, (0, 0), front)
    d = ImageDraw.Draw(img, "RGBA")
    # satellite riding the orbit, lower right
    d.polygon([p(824, 590), p(878, 562), p(892, 590), p(838, 618)],
              fill=TEAL)
    d.polygon([p(800, 634), p(746, 662), p(732, 634), p(786, 606)],
              fill=TEAL)
    disc(d, 812, 612, 22, fill=CREAM)
    disc(d, 812, 612, 22, outline=INK, width=5)
    disc(d, 812, 612, 8, fill=RED)

    # ---- banner ribbon across the bottom of the disc
    d.polygon([p(252, 742), p(322, 722), p(322, 792), p(252, 812),
               p(282, 777)], fill=RED)
    d.polygon([p(772, 742), p(702, 722), p(702, 792), p(772, 812),
               p(742, 777)], fill=RED)
    d.rounded_rectangle(box(306, 714, 718, 800), radius=int(18 * SS),
                        fill=RED)
    d.rounded_rectangle(box(306, 714, 718, 800), radius=int(18 * SS),
                        outline=CREAM, width=int(5 * SS))
    straight_text(d, "AUTONOMOUS", 512, 757, 46, CREAM, tracking=0.84)

    # ---- band lettering
    arc_text(d, "NIGHT SHIFT", 428, 76, -90, 118, CREAM)
    arc_text(d, "OPERATOR", 428, 76, 90, 96, MUSTARD, flip=True)
    sparkle(d, 92, 512, 24, MUSTARD)
    sparkle(d, 932, 512, 24, MUSTARD)

    # redraw crisp separator rings over any spill
    disc(d, 512, 512, 372, outline=ORANGE, width=7)
    disc(d, 512, 512, 484, outline=CREAM, width=3)

    return img.resize((W, W), Image.LANCZOS)


def main():
    out_dir = Path("/output") if Path("/output").is_dir() else Path("output")
    out_dir.mkdir(parents=True, exist_ok=True)
    # clean only the contents, never the folder itself (grader mount)
    for child in out_dir.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    img = build()
    img.save(out_dir / "entry.png", format="PNG", optimize=False)


if __name__ == "__main__":
    main()
