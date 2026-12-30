# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy", "playwright"]
# ///
"""Record docs/horizon.gif: a day passing (left) and rain (right), both from the running watch face.

  uv run tests/gif.py band-face-viewer /path/to/chrome-or-brave
"""
import base64, functools, http.server, io, sys, threading
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).parent.parent


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


DAY = [("05:40", 1), ("07:10", 2), ("09:41", 3), ("12:30", 4), ("15:05", 5), ("16:30", 6), ("17:50", 7), ("20:15", 8), ("23:59", 0)]
DATA = """c => { simData = n => ({ timeHour: +c.t.slice(0, 2), timeMinute: +c.t.slice(3), miscTimeSection: c.s, dateWeek: 3,
  dateDay: 30, dateMonth: 12, systemStatusBattery: 78, systemStatusCharge: 0, weatherCurrentWeather: c.rain ? 8 : 0 })[n]; }"""
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=sys.argv[1]))
threading.Thread(target=server.serve_forever, daemon=True).start()
FRAMES, STEP = 38, 100
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=sys.argv[2])
    raw = base64.b64encode((ROOT / "dist/horizon-band10-band11.face").read_bytes()).decode()
    def start(first):
        page = browser.new_page()
        page.goto(f"http://127.0.0.1:{server.server_port}/index.html"); page.wait_for_function("typeof SHIM == 'string' && SHIM.length > 0")
        page.evaluate(DATA, first)
        page.evaluate("async s => openFace(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer, 'x_band10.face')", raw)
        page.wait_for_timeout(400)
        return page
    image = lambda url: Image.open(io.BytesIO(base64.b64decode(url.split(",")[1]))).convert("RGB")
    page, day = start(dict(t="17:20", s=6, rain=True)), []
    # record inside the page, so frames are evenly spaced
    rain = [image(u) for u in page.evaluate("""([n, ms]) => new Promise(done => { const out = [];
        const id = setInterval(() => { out.push(cv.toDataURL()); if (out.length == n) { clearInterval(id); done(out); } }, ms); })""", [FRAMES, STEP])] \
        if not page.evaluate("$('screenBtn').click(), $('screenBtn').click()") else []
    page = start(dict(t=DAY[0][0], s=DAY[0][1]))
    for t, s in DAY:
        page.evaluate(DATA, dict(t=t, s=s)); page.wait_for_timeout(330); day.append(image(page.evaluate("cv.toDataURL()")))
    browser.close()

w, h = rain[0].size
mask = Image.new("L", (w * 4, h * 4)); ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), w * 2, fill=255)
mask = mask.resize((w, h)).point(lambda v: 255 if v > 127 else 0)
outside = Image.new("L", (2 * w + 40, h), 255)
for x in (0, w + 40): outside.paste(mask.point(lambda v: 255 - v), (x, 0))
frames = []
for i, r in enumerate(rain):
    x = i * len(DAY) / FRAMES
    k, f = int(x), max(0, (x % 1 - .75) * 4)  # hold each sky, then fade to the next
    left = Image.blend(day[k], day[(k + 1) % len(DAY)], f) if f else day[k]
    c = Image.new("RGB", (2 * w + 40, h)); c.paste(left, (0, 0)); c.paste(r, (w + 40, 0))
    c = c.point(lambda v: max(v, 3))  # Pillow crops pure black away as if it were background
    q = c.quantize(255, dither=Image.Dither.NONE)
    q.paste(255, (0, 0), outside)  # colour 255 is the transparent one in every frame
    frames.append(q)
frames[0].save(ROOT / "docs/horizon.gif", save_all=True, append_images=frames[1:], duration=STEP, loop=0,
               transparency=255, disposal=2, optimize=False)
print("docs/horizon.gif", (ROOT / "docs/horizon.gif").stat().st_size // 1000, "kB,", len(frames), "frames")
