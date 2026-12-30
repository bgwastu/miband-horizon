# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy"]
# ///
"""Draw docs/states.png (all nine skies) and docs/preview.png (the main states)."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parent.parent))
import build as b

s = b.SCREENS["band10-band11"]
a, sky, aod = b.artwork(s)
sky, y0 = b.crop_rows(sky)


def sheet(faces, path):
    gap = 24
    out = Image.new("RGBA", (len(faces) * (s["w"] + gap) + gap, s["h"] + 2 * gap))
    mask = Image.new("L", (s["w"] * 4, s["h"] * 4))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s["w"] * 4 - 1, s["h"] * 4 - 1), s["w"] * 2, fill=255)
    mask = mask.resize((s["w"], s["h"]))
    for i, f in enumerate(faces):
        out.paste(f, (gap + i * (s["w"] + gap), gap), mask)
    out.save(path, optimize=True)


def always_on():
    singles, lists, _, at = b.always_on(s, aod)
    c = Image.new("RGBA", (s["w"], s["h"]), "black")
    t, week, d = lists
    for (_, _, x, y), ims in zip(at, ([t[1], t[7]], [t[2], t[0]], [week[3]], [d[3], d[0]], singles, [d[1], d[2]])):
        for im in ims:
            c.alpha_composite(im, (x, y)); x += im.width
    return c


docs = Path(__file__).parent.parent / "docs"
f = lambda **k: b.compose(s, a, sky, y0, **k)
sheet([f(section=i) for i in range(9)], docs / "states.png")
sheet([f(section=3, hour="09", minute="41"), f(), f(section=8, hour="21", minute="08", battery="15", mode="r"),
       f(section=0, hour="02", minute="30", battery="64", mode="y"), always_on()], docs / "preview.png")
