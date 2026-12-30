# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy"]
# ///
"""Build the Horizon watch face:  uv run build.py

Draws every image, fills in the layout and writes dist/*.face.
Each file holds two screens: a Lua one (main.lua) and a native always-on one.
"""
import functools, io, struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
FONT = HERE / "fonts/KronaOne-Regular.ttf"
WEEK = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"]
FACE_ID, NAME = "483920175", "Horizon"
COLOR = {"n": "#b4b4b4", "y": "#ffd966", "r": "#ff5a50"}  # normal, charging, low

# caps = letter height; the rest are top edges of each row. horizon = top of the planet.
SCREENS = {
    "band10-band11": dict(w=212, h=520, big=48, small=19, hour=91, minute=153, date=219, battery=455, horizon=344),
    "band9": dict(w=192, h=490, big=44, small=17, hour=85, minute=142, date=204, battery=430, horizon=324),
    "band8pro-9pro-10pro": dict(w=336, h=480, big=68, small=26, hour=52, minute=138, date=230, battery=412, horizon=325),
}

# ---------------------------------------------------------------- artwork
# (near sky, high sky, sky height, sun, sun size, ground, rim)
SKIES = [
    ((26, 52, 74), (8, 20, 38), .10, None, 0, (4, 20, 40), (120, 160, 190)),            # night
    ((112, 108, 100), (34, 52, 80), .20, (255, 236, 190), .17, (92, 52, 30), (255, 226, 190)),  # sunrise
    ((130, 180, 235), (26, 74, 140), .20, None, 0, (6, 50, 112), (240, 248, 255)),      # early morning
    ((190, 232, 255), (0, 96, 226), .13, (255, 255, 255), .09, (40, 84, 128), (255, 255, 255)),  # morning
    ((110, 190, 236), (0, 92, 170), .16, None, 0, (4, 42, 88), (255, 255, 255)),        # midday
    ((130, 170, 250), (0, 62, 214), .16, None, 0, (4, 36, 92), (240, 246, 255)),        # afternoon
    ((180, 160, 236), (58, 72, 158), .20, None, 0, (74, 62, 108), (238, 226, 255)),     # early evening
    ((150, 66, 88), (50, 36, 92), .20, (255, 224, 196), .13, (112, 48, 62), (255, 196, 176)),  # sunset
    ((26, 48, 82), (8, 20, 50), .10, None, 0, (8, 30, 66), (96, 134, 184)),             # late evening
]
STARS = [(.07, .77), (.45, .75), (.68, .71), (.29, .87), (.79, .84), (.88, .66), (.17, .62)]


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def planet_radius(s):
    return max(1.6 * s["w"], 0.8 * s["h"])


def background(i, s):
    near, high, tall, sun, sun_size, ground, rim = SKIES[i]
    w, h, top = s["w"], s["h"], s["horizon"]
    y, x = np.mgrid[0:h, 0:w].astype(float)
    x -= (w - 1) / 2
    radius = planet_radius(s)
    up = radius - np.hypot(x, y - top - radius)  # < 0 above the horizon
    alt = np.maximum(-up, 0) / h
    v = lambda c: np.array(c, float)
    img = v(near) * np.exp(-alt / (tall * .38))[..., None] + v(high) * np.exp(-(alt / (tall * 1.25)) ** 1.5)[..., None]
    if sun:
        d = np.hypot(x / 1.25, y - top) / h
        img = img + v(sun) * (1.1 * np.exp(-(d / (sun_size * .42)) ** 2) + .3 * np.exp(-d / (sun_size * .5)))[..., None]
    if i in (0, 8):
        for sx, sy in STARS:
            img[int(sy * top), int(sx * w)] += 110
    depth = np.maximum(up, 0) / h
    land = v(ground) * (np.exp(-depth / .045) * np.exp(-(x / (w * .62)) ** 2))[..., None]
    img = np.where((up > 0)[..., None], land, img)
    img = img + v(rim) * (np.exp(-(up / (h / 520 * 1.15)) ** 2) * .9)[..., None]
    img = 262 * (1 - np.exp(-img / 190))  # soft shoulder, so glows never clip to flat white
    fade = smooth(.12, .42, y / h) * (1 - smooth(.76, .85, y / h))  # pure black edges save power
    return Image.fromarray(np.clip(img * fade[..., None], 0, 255).astype(np.uint8))


@functools.lru_cache
def font_for(caps):
    size = lambda z: ImageFont.truetype(FONT, z / 4)
    def height(f):
        b = f.getbbox("E")
        return b[3] - b[1]
    return min((size(z) for z in range(caps * 4, caps * 8)), key=lambda f: abs(height(f) - caps))


def text(t, caps, color, width=None):
    """Text on a transparent cell exactly `caps` tall (plus 1px for round letters)."""
    f = font_for(caps)
    w = width or round(f.getlength(t))
    cell = Image.new("L", (w, caps + 2))
    ImageDraw.Draw(cell).text((w / 2, caps + 1), t, font=f, fill=255, anchor="ms")
    out = Image.new("RGBA", cell.size, color)
    out.putalpha(cell)
    return out


def digits(caps, color):
    f = font_for(caps)
    w = max(round(f.getlength(str(d))) for d in range(10))
    return [text(str(d), caps, color, w) for d in range(10)]


def icon(kind, caps, color):
    k, u = 8, caps / 19
    w = round((33 if kind == "battery" else 17) * u)
    cell = Image.new("L", (w * k, (caps + 2) * k))
    d = ImageDraw.Draw(cell)
    p = lambda *v: tuple(round((n * u + (j % 2)) * k) for j, n in enumerate(v))  # +1px top margin
    if kind == "battery":
        d.rounded_rectangle(p(0, 0, 29.9, 18.9), 5 * u * k, outline=255, width=round(2.2 * u * k))
        d.rounded_rectangle(p(31, 6, 32.9, 13), u * k, fill=255)
    else:
        d.polygon([p(10.5, 0), p(1, 11), p(7.5, 11), p(5, 19), p(15.5, 7.5), p(9, 7.5)], fill=255)
    out = Image.new("RGBA", (w, caps + 2), color)
    out.putalpha(cell.resize(out.size, Image.LANCZOS))
    return out


def raindrop(near, s):
    """A thin slanted streak that fades out towards the top."""
    k, h = 8, drop_height(s)
    w = max(4, h // 5)
    cell = Image.new("L", (w * k, h * k))
    ImageDraw.Draw(cell).line((w * k - 1.5 * k, k, 1.5 * k, h * k - k), fill=255, width=round((1.5 if near else 1) * k * s["small"] / 19))
    a = np.asarray(cell.resize((w, h), Image.LANCZOS)) * np.linspace(.15, 1, h)[:, None] * (.62 if near else .4)
    out = Image.new("RGBA", (w, h), "#bed7ff")
    out.putalpha(Image.fromarray(a.astype(np.uint8)))
    return out


def drop_height(s):
    return round(s["small"] * 1.05)


def grey(v):
    return "#" + f"{v:02x}" * 3


def artwork(s):
    """Every image of the main screen by name, plus the always-on sets."""
    big, small = s["big"], s["small"]
    a = {f"h{i}": g for i, g in enumerate(digits(big, "#ffffff"))}
    a |= {f"m{i}": g for i, g in enumerate(digits(big, grey(205)))}
    a |= {f"d{i}": g for i, g in enumerate(digits(small, grey(200)))}
    a |= {f"w{i}": text(t, small, grey(200)) for i, t in enumerate(WEEK)}
    a["ds"] = text("/", small, grey(200))
    for c, color in COLOR.items():
        a |= {f"{c}{i}": g for i, g in enumerate(digits(small, color))}
        a[c + "p"] = text("%", small, color)
        a[c + "i"] = icon("bolt" if c == "y" else "battery", small, color)
    a |= {f"rain{near}": raindrop(near, s) for near in (0, 1)}
    sky = [background(i, s) for i in range(9)]
    aod = dict(time=digits(big, grey(128)), date=digits(small, grey(97)), slash=text("/", small, grey(97)),
               week=[text(t, small, grey(97)) for t in WEEK])
    return a, sky, aod


# ---------------------------------------------------------------- layout
def lua(v):
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {lua(x)}" for k, x in v.items()) + " }"
    return str(v)


def layout(s, a, sky_y):
    u = s["small"] / 19
    inner = round(21.9 * u)
    return dict(
        w=s["w"], h=s["h"], gap=round(9 * u), igap=round(7 * u),
        horizon=s["horizon"], radius=round(planet_radius(s)), drop=drop_height(s),
        y=dict(sky=sky_y, **{k: s[k] - 1 for k in ("hour", "minute", "date", "battery")}),
        fill=dict(x=round(4 * u), y=1 + round(4 * u), w=inner, h=s["small"] - 2 * round(4 * u), r=round(1.5 * u)),
        color={c: "0x" + v[1:].upper() for c, v in COLOR.items()},
        width={n: im.width for n, im in a.items()})


def crop_rows(sky):
    """All backgrounds share one box without the black rows, to save memory on the band."""
    rows = np.max([np.asarray(im).max((1, 2)) for im in sky], 0) > 1
    y0, y1 = np.flatnonzero(rows)[[0, -1]]
    return [im.crop((0, y0, im.width, y1 + 1)) for im in sky], int(y0)


# ---------------------------------------------------------------- .face packing
# Format notes: github.com/utsabfdahal/band10-toolkit and github.com/m0tral/EasyFace
def pixels(im):
    im = im.convert("RGBA")
    arr = np.asarray(im).reshape(-1, 4)
    colors, index = np.unique(arr, axis=0, return_inverse=True)
    if len(colors) > 256:
        raise ValueError(f"{len(colors)} colours in an indexed image")
    pal = np.zeros((256, 4), np.uint8)
    pal[:len(colors)] = colors[:, [2, 1, 0, 3]]
    return pal.tobytes() + index.astype(np.uint8).tobytes()


def image_block(ims, is_list):
    assert len({im.size for im in ims}) == 1, "list images must share one size"
    data = b"".join(map(pixels, ims))
    return struct.pack("<BBHHHI", 0x10, len(ims) if is_list else 0, 0, *ims[0].size, len(data)) + data


def file_block(name, data):
    return struct.pack("<I16x", len(name) << 24 | len(data)) + name.encode() + data


def number(source, images):  # two digits, leading zero, left aligned
    return struct.pack("<2sBBIII4x", bytes(source), 2, 0x15, 0x03E80000, 3 << 24 | images, 0)


def picture(source, images):  # one image per value, starting at 0
    return struct.pack("<2sBBIII", bytes(source), 0, 0x20, 0, 3 << 24 | images, 0)


HOUR, MINUTE, MONTH, DAY, WEEKDAY = (8, 0x11), (0x10, 0x11), (0x10, 0x12), (0x18, 0x12), (0x20, 0x12)


def pack(files, preview, singles, lists, widgets, aod):
    """files: {name: bytes} with main.lua. aod: [(kind, index, x, y)], kind 2 = image, 7 = widget."""
    names = list(files)
    screens = [
        {0: [struct.pack("<IHH8x", 5 << 24 | names.index("lua/main.lua"), 0, 0)],
         5: [file_block(n, files[n]) for n in names]},
        {0: [struct.pack("<IHH8x", k << 24 | i, x, y) for k, i, x, y in aod],
         2: [image_block([im], False) for im in singles],
         3: [image_block(l, True) for l in lists],
         7: widgets},
    ]
    preview = image_block([preview], False)
    pos = 0xA8 + 0x58 * len(screens)
    heads, body, preview_at = [], b"", 0
    for n, sections in enumerate(screens):
        count = sum(map(len, sections.values()))
        table_at, data_at = pos, pos + 16 * count
        table, data, head = b"", b"", b""
        for kind in range(10):
            items = sections.get(kind, [])
            head += struct.pack("<II", len(items), table_at + len(table))
            for i, item in enumerate(items):
                table += struct.pack("<IIII", kind << 24 | i, 0, data_at + len(data), len(item))
                data += item + bytes(-len(item) % 4)
        if n == 0:
            preview_at = data_at + len(data)
            data += preview + bytes(-len(preview) % 4)
        # section slots: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
        heads.append(struct.pack("<II", 0, preview_at if n == 0 else 0) + head)
        body += table + data
        pos += len(table) + len(data)
    main = struct.pack("<4s12xI8xHHII10s54x64s", b"\x5a\xa5\x34\x12", 0x800, len(screens), len(screens) + 2,
                       preview_at, 0, FACE_ID.encode(), NAME.encode())
    assert len(main) == 0xA8 and all(len(h) == 0x58 for h in heads)
    return main + b"".join(heads) + body


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def compose(s, a, sky, sky_y, section=7, hour="17", minute="20", week=3, date="30/12", battery="78", mode="n"):
    """The picture shown in the band's face list. Same rules as main.lua."""
    g = layout(s, a, sky_y)
    c = Image.new("RGBA", (s["w"], s["h"]), "black")
    c.paste(sky[section], (0, sky_y))
    def row(names, y):
        x = first = (s["w"] - sum(n if isinstance(n, int) else a[n].width for n in names)) // 2
        for n in names:
            if isinstance(n, int): x += n; continue
            c.alpha_composite(a[n].convert("RGBA"), (x, y)); x += a[n].width
        return first
    row(["h" + d for d in hour], g["y"]["hour"])
    row(["m" + d for d in minute], g["y"]["minute"])
    row([f"w{week}", g["gap"]] + ["d" + ("s" if d == "/" else d) for d in date], g["y"]["date"])
    x = row([mode + "i", g["igap"]] + [mode + d for d in battery] + [mode + "p"], g["y"]["battery"])
    if mode != "y":
        f = g["fill"]; x += f["x"]; y = g["y"]["battery"] + f["y"]
        ImageDraw.Draw(c).rounded_rectangle((x, y, x + max(2, f["w"] * int(battery) // 100) - 1, y + f["h"] - 1), f["r"], fill=COLOR[mode])
    return c


def always_on(s, art):
    """Native screen. Numbers sit at fixed places, so the weekday is centred on average."""
    t, d, slash = art["time"], art["date"], art["slash"]
    gap = round(9 * s["small"] / 19)
    widest = max(im.width for im in art["week"])
    week = []
    for im in art["week"]:
        cell = Image.new("RGBA", (widest, im.height))
        cell.paste(im, (widest - im.width, 0))
        week.append(cell)
    dw = d[0].width
    average = sorted(im.width for im in art["week"])[3]
    x = (s["w"] - (average + gap + 4 * dw + slash.width)) // 2 + average + gap
    tx, y = (s["w"] - 2 * t[0].width) // 2, s["date"] - 1
    widgets = [number(HOUR, 0), number(MINUTE, 0), picture(WEEKDAY, 1), number(DAY, 2), number(MONTH, 2)]
    places = [(7, 0, tx, s["hour"] - 1), (7, 1, tx, s["minute"] - 1), (7, 2, x - gap - widest, y),
              (7, 3, x, y), (2, 0, x + 2 * dw, y), (7, 4, x + 2 * dw + slash.width, y)]
    return [slash], [t, week, d], widgets, places


def build(name, s, out, art=artwork):
    a, sky, aod = art(s)
    sky, sky_y = crop_rows(sky)
    code = (HERE / "main.lua").read_text().replace("local G --@LAYOUT@", "local G = " + lua(layout(s, a, sky_y)))
    files = {f"lua/{n}.png": png(im) for n, im in a.items()}
    files |= {f"lua/bg{i}.png": png(im) for i, im in enumerate(sky)}
    files["lua/main.lua"] = code.encode()
    face = compose(s, a, sky, sky_y)
    preview = face.convert("RGB").quantize(256, dither=0).convert("RGBA")
    data = pack(files, preview, *always_on(s, aod))
    out.mkdir(exist_ok=True)
    path = out / f"horizon-{name}.face"
    path.write_bytes(data)
    print(f"{path.name}: {len(data) / 1000:.0f} kB, background {sky[0].size}")
    return path


if __name__ == "__main__":
    for name, screen in SCREENS.items():
        build(name, screen, HERE / "dist")
