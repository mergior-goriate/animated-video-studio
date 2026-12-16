"""Draw editable illustrated backgrounds. No imported art or fonts required."""
import argparse
import math
import random
from pathlib import Path

from style_engineering import load_profile

SETS = ("observatory", "nature", "laboratory", "interior", "historical", "exterior", "abstract")


def draw(name, target, profile=None, phase=0.0):
    from PIL import Image, ImageDraw
    if name not in SETS or not 0 <= phase <= 1:
        raise ValueError("Choose a set and shadow fraction between zero and one")
    rng = random.Random(12)
    sky, ink, accent, pale = "#112144", "#081631", "#ffbf61", "#bbdfeb"
    if profile:
        palette = load_profile(profile)["palette"]
        def first(key):
            value = palette[key]
            return value if isinstance(value, str) else value[0]
        sky, ink, accent = map(first, ("background", "base", "accents"))
    im = Image.new("RGB", (1600, 900), sky)
    pen = ImageDraw.Draw(im)
    for i in range(320):
        x, y, r = rng.randrange(1600), rng.randrange(900), rng.choice([1, 2, 2, 3])
        pen.ellipse((x-r, y-r, x+r, y+r), rng.choice([pale, "#457197", "#739fc4"]))
    if name == "observatory":
        for r in [299, 330, 468]:
            pen.ellipse((1110-r, 420-r, 1110+r, 420+r), outline="#294566", width=2)
        for d in range(0, 360, 6):
            angle = math.radians(d)
            pen.line([(1110+r*math.cos(angle), 420+r*math.sin(angle)) for r in
                      (330, 345 if d%30 == 0 else 337)], accent, 3)
        pen.ellipse((872, 182, 1348, 658), "#ffe4a5")
        for _ in range(72):
            x, y = rng.randint(-202, 202), rng.randint(-202, 202)
            r = rng.randint(3, 29)
            if math.hypot(x, y) + r < 235:
                pen.ellipse((1110+x-r, 420+y-r, 1110+x+r, 420+y+r), rng.choice(["#edc583", "#f7d595"]))
        for y in range(-237, 238):
            span = math.sqrt(238**2-y**2)
            if phase:
                pen.line((1110-span, 420+y, 1110+(2*phase-1)*span, 420+y), "#344c70")
        pen.arc((675, 271, 1545, 569), 5, 163, pale, 3)
        pen.ellipse((1427, 495, 1461, 529), accent)
    elif name in ("nature", "exterior", "historical"):
        pen.ellipse((950, 96, 1260, 406), accent)
        for offset, color in [(0, "#467e90"), (155, "#20536b"), (285, ink)]:
            pen.polygon([(0, 900)]+[(i*160, 355+offset+rng.randint(-122, 115))
                                     for i in range(11)]+[(1600, 900)], color)
        if name == "historical":
            for x in range(820, 1450, 128):
                pen.rectangle((x, 370, x+55, 720), pale)
                pen.rectangle((x-10, 351, x+65, 372), accent)
            pen.polygon([(760, 350), (1100, 193), (1430, 350)], pale)
        elif name == "exterior":
            for x in range(730, 1590, 98):
                y = rng.randint(420, 640)
                pen.rectangle((x, y, x+90, 810), ink)
                for row in range(y+15, 788, 40):
                    pen.rectangle((x+13, row, x+35, row+18), accent)
    elif name in ("laboratory", "interior"):
        for y in [180, 403, 626]:
            pen.rectangle((795, y, 1545, y+32), ink)
            for x in range(830, 1480, 85):
                color = rng.choice([pale, accent, "#62bdb6"])
                if name == "laboratory":
                    pen.rounded_rectangle((x, y-90, x+63, y), 18, color)
                    pen.rectangle((x+19, y-139, x+43, y-72), color)
                    pen.rectangle((x+7, y-64, x+56, y-30), ink)
                else:
                    pen.rectangle((x, y-rng.randint(90, 171), x+60, y), color)
                    pen.line((x, y-32, x+60, y-32), ink, 6)
    else:
        for r in range(490, 20, -37):
            pen.arc((1070-r, 470-r, 1070+r, 470+r), r, r+255, accent if r%2 else pale, 17)
    pen.polygon([(0, 795), (1600, 745), (1600, 900), (0, 900)], ink)
    with target.open("xb") as fp:
        im.save(fp, "PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=SETS)
    parser.add_argument("output", type=Path)
    parser.add_argument("--style")
    parser.add_argument("--phase", type=float, default=0)
    a = parser.parse_args()
    draw(a.name, a.output, a.style, a.phase)
