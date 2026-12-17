"""A sleepy owl barista pouring a hilariously crooked latte-art heart.

Deterministic PIL illustration at 2x, downscaled to 1024x1024. One eye
half-shut, ruffled feathers, apron, tilted milk pitcher, and a heart whose
tip bends sideways in the mug. No network; fixed seed only.
Writes $MAKEFUN_OUTPUT_DIR/entry.png, else /output/entry.png, else ./entry.png.
"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

S = 2
W = H = 1024 * S

WALL = (246, 222, 190)
CREAM = (253, 244, 224)
BROWN = (146, 96, 62)
BROWN_D = (104, 64, 40)
OWL = (168, 116, 78)
OWL_D = (122, 80, 50)
BELLY = (244, 220, 184)
INK = (48, 36, 30)
CORAL = (226, 96, 80)
TEAL = (74, 150, 144)
COFFEE = (122, 72, 40)
FOAM = (252, 240, 218)
STEEL = (186, 196, 206)
STEEL_D = (120, 132, 146)


def sc(box):
    return [v * S for v in box]


def font(size):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size * S)
        except OSError:
            continue
    return ImageFont.load_default()


def heart_points(cx, cy, scale, crooked=0.0):
    """Parametric heart; `crooked` shears the lower tip sideways."""
    pts = []
    for i in range(80):
        t = 2 * math.pi * i / 80
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        # bend: the further below centre, the further right the tip leans,
        # and the left lobe is drawn smaller than the right
        bend = crooked * max(0.0, -y) ** 1.35
        squash = 0.82 if x < 0 else 1.12
        pts.append(((cx + x * scale * squash + bend) * S, (cy - y * scale * 0.72) * S))
    return pts


def draw():
    img = Image.new("RGB", (W, H), WALL)
    d = ImageDraw.Draw(img, "RGBA")

    # --- cozy cafe: arch, menu board, pendant lamps, shelf of cups ---
    d.rounded_rectangle(sc([56, 48, 968, 880]), 56 * S, fill=CREAM)
    d.rounded_rectangle(sc([700, 110, 920, 330]), 22 * S, fill=(64, 74, 72))
    d.text((810 * S, 150 * S), "MENU", font=font(40), fill=FOAM, anchor="mm")
    for i, w in enumerate((150, 118, 140)):
        d.line(sc([810 - w // 2, 205 + i * 42, 810 + w // 2, 205 + i * 42]),
               fill=(200, 216, 208), width=9 * S)
    d.ellipse(sc([782, 282, 838, 318]), fill=FOAM)  # chalk cup doodle
    d.arc(sc([830, 286, 862, 314]), 270, 90, fill=FOAM, width=7 * S)
    for x in (210, 470):
        d.line(sc([x, 48, x, 150]), fill=INK, width=7 * S)
        d.polygon([(x - 62) * S, 216 * S, (x + 62) * S, 216 * S, x * S, 148 * S], fill=CORAL)
        d.ellipse(sc([x - 26, 206, x + 26, 252]), fill=(252, 214, 120))
    d.rectangle(sc([96, 356, 330, 376]), fill=BROWN)
    for x, c in ((120, TEAL), (188, CORAL), (256, (244, 178, 80))):
        d.rounded_rectangle(sc([x, 306, x + 52, 358]), 10 * S, fill=c)
        d.arc(sc([x + 44, 316, x + 76, 348]), 270, 90, fill=c, width=8 * S)

    # --- counter ---
    d.rectangle(sc([0, 806, 1024, 1024]), fill=BROWN)
    d.rectangle(sc([0, 806, 1024, 842]), fill=BROWN_D)
    for x in range(40, 1024, 190):
        d.line(sc([x, 930, x + 110, 930]), fill=BROWN_D, width=5 * S)
    d.ellipse(sc([560, 900, 950, 962]), fill=(0, 0, 0, 46))  # mug shadow

    # --- owl body (behind the counter) ---
    d.ellipse(sc([196, 330, 560, 856]), fill=OWL, outline=OWL_D, width=9 * S)
    d.ellipse(sc([262, 560, 494, 856]), fill=BELLY)
    for row in range(4):  # belly scallops
        for col in range(4):
            x, y = 300 + col * 52 + (row % 2) * 26, 610 + row * 56
            d.arc(sc([x - 24, y - 20, x + 24, y + 22]), 15, 165, fill=(216, 182, 140), width=7 * S)
    # ruffled ear tufts, one flopped over
    d.polygon([(252 * S, 392 * S), (196 * S, 268 * S), (330 * S, 330 * S)], fill=OWL_D)
    d.polygon([(452 * S, 336 * S), (566 * S, 300 * S), (500 * S, 410 * S)], fill=OWL_D)
    d.polygon([(300 * S, 348 * S), (272 * S, 262 * S), (356 * S, 322 * S)], fill=OWL)
    for x, y, a in ((238, 470, -30), (520, 500, 25), (252, 560, -20)):  # stray ruffled feathers
        d.line(sc([x, y, x + a, y - 44]), fill=OWL_D, width=11 * S)

    # face disc
    d.ellipse(sc([244, 368, 516, 640]), fill=BELLY)
    # wide eye (trying hard) and half-shut eye (losing)
    d.ellipse(sc([288, 448, 384, 544]), fill=(255, 255, 255), outline=INK, width=6 * S)
    d.ellipse(sc([318, 472, 362, 516]), fill=INK)
    d.ellipse(sc([330, 480, 346, 496]), fill=(255, 255, 255))
    d.ellipse(sc([398, 448, 494, 544]), fill=(255, 255, 255), outline=INK, width=6 * S)
    d.ellipse(sc([426, 488, 466, 528]), fill=INK)
    d.pieslice(sc([392, 438, 500, 546]), 180, 360, fill=OWL)  # heavy lid drooping down
    d.arc(sc([398, 448, 494, 544]), 180, 360, fill=INK, width=9 * S)
    for i in range(3):  # lashes on the droopy lid
        x = 424 + i * 24
        d.line(sc([x, 500, x - 6, 522]), fill=INK, width=7 * S)
    # sleepy brows + tiny beak, slightly open with concentration
    d.arc(sc([284, 420, 388, 480]), 205, 320, fill=OWL_D, width=11 * S)
    d.arc(sc([394, 424, 498, 484]), 220, 335, fill=OWL_D, width=11 * S)
    d.polygon([(380 * S, 540 * S), (352 * S, 574 * S), (408 * S, 574 * S)], fill=(240, 158, 66),
              outline=BROWN_D, width=5 * S)
    d.polygon([(364 * S, 578 * S), (396 * S, 578 * S), (380 * S, 600 * S)], fill=(214, 120, 52))
    for side in (-1, 1):  # blush
        d.ellipse(sc([380 + side * 118 - 32, 552, 380 + side * 118 + 32, 592]),
                  fill=(244, 150, 138, 180))
    # Zzz drifting up
    for x, y, size in ((540, 330, 54), (596, 262, 72), (664, 176, 96)):
        d.text((x * S, y * S), "Z", font=font(size), fill=TEAL, anchor="mm")

    # --- apron with a coffee-heart pocket ---
    d.rounded_rectangle(sc([286, 618, 474, 856]), 40 * S, fill=TEAL, outline=(52, 110, 106), width=7 * S)
    d.rectangle(sc([286, 618, 474, 656]), fill=CORAL)
    d.line(sc([316, 618, 296, 566]), fill=TEAL, width=15 * S)
    d.line(sc([444, 618, 464, 566]), fill=TEAL, width=15 * S)
    d.polygon(heart_points(380, 748, 3.4), fill=FOAM)
    # name tag
    d.rounded_rectangle(sc([404, 668, 470, 700]), 8 * S, fill=FOAM)
    d.text((437 * S, 685 * S), "OWL", font=font(24), fill=INK, anchor="mm")

    # left wing resting on the counter, right wing reaching to the pitcher
    d.ellipse(sc([168, 640, 300, 850]), fill=OWL_D)
    d.line(sc([486, 640, 622, 560]), fill=OWL_D, width=64 * S)
    d.ellipse(sc([592, 522, 668, 598]), fill=OWL)

    # --- mug, big in the foreground, coffee surface seen from above ---
    d.rounded_rectangle(sc([596, 700, 914, 948]), 46 * S, fill=CORAL, outline=(178, 66, 54), width=9 * S)
    d.arc(sc([884, 742, 1006, 900]), 270, 90, fill=(178, 66, 54), width=34 * S)
    d.ellipse(sc([596, 648, 914, 776]), fill=(255, 238, 224), outline=(178, 66, 54), width=9 * S)
    d.ellipse(sc([622, 662, 888, 762]), fill=COFFEE)
    d.ellipse(sc([646, 674, 864, 750]), fill=(150, 94, 54))
    # THE crooked heart: one lobe small, tip bent hard sideways, plus a splodge
    d.polygon(heart_points(726, 714, 5.0, crooked=2.1), fill=FOAM)
    d.ellipse(sc([812, 724, 852, 748]), fill=FOAM)
    d.ellipse(sc([664, 730, 692, 748]), fill=(252, 240, 218, 200))
    # steam over the mug
    for x in (690, 800):
        pts = [(x + 22 * math.sin(t / 34.0), 640 - t) for t in range(0, 92, 6)]
        d.line([(px * S, py * S) for px, py in pts], fill=(255, 255, 255, 190), width=10 * S)

    # --- milk pitcher, tilted, pouring a thin stream into the heart ---
    pitcher = Image.new("RGBA", (300 * S, 320 * S), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pitcher)
    pd.polygon([(70 * S, 70 * S), (230 * S, 70 * S), (206 * S, 280 * S), (94 * S, 280 * S)],
               fill=STEEL, outline=STEEL_D, width=8 * S)
    pd.ellipse([62 * S, 44 * S, 238 * S, 96 * S], fill=FOAM, outline=STEEL_D, width=7 * S)
    pd.polygon([(226 * S, 58 * S), (292 * S, 96 * S), (228 * S, 118 * S)], fill=STEEL,
               outline=STEEL_D, width=7 * S)  # spout
    pd.arc([8 * S, 96 * S, 96 * S, 226 * S], 90, 270, fill=STEEL_D, width=20 * S)  # handle
    pd.rectangle([96 * S, 150 * S, 204 * S, 172 * S], fill=(214, 226, 236))
    pitcher = pitcher.resize((216 * S, 230 * S), Image.LANCZOS)
    pitcher = pitcher.rotate(-42, resample=Image.BICUBIC, expand=True)
    img.paste(pitcher, (548 * S, 318 * S), pitcher)
    d = ImageDraw.Draw(img, "RGBA")
    # milk stream: from the lowered spout down to the heart, wobbling
    pts = [(788 + 9 * math.sin(t / 26.0), 508 + t) for t in range(0, 180, 5)]
    d.line([(px * S, py * S) for px, py in pts], fill=(205, 182, 158), width=19 * S)
    d.line([(px * S, py * S) for px, py in pts], fill=FOAM, width=12 * S)
    d.ellipse(sc([762, 682, 800, 706]), fill=FOAM)  # splash where it lands
    # a few escaped milk drops on the counter
    for x, y, r in ((560, 884, 13), (596, 906, 9), (528, 912, 8)):
        d.ellipse(sc([x - r, y - r // 2, x + r, y + r // 2]), fill=FOAM)

    return img.resize((1024, 1024), Image.LANCZOS)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        draw().save(os.path.join(out_dir, "entry.png"), "PNG", optimize=True)
    except OSError:
        draw().save("entry.png", "PNG", optimize=True)


if __name__ == "__main__":
    main()
