# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy", "playwright"]
# ///
"""Run every built .face in band-face-viewer and compare it with the design.

  git clone https://github.com/hassan-xsf/band-face-viewer
  uv run tests/simulate.py band-face-viewer /path/to/chrome-or-brave
"""
import base64, functools, http.server, io, struct, sys, threading
from pathlib import Path
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import build as b

VIEWER, BROWSER = sys.argv[1:3]
DIST = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / "dist"
DEVICE = {"band10-band11": "band10", "band9": "band9", "band8pro-9pro-10pro": "band10pro"}

base = dict(section=7, hour="17", minute="20", week=3, date="30/12", battery="78", mode="n")
CASES = [base | dict(section=i) for i in range(9)]
CASES += [base | dict(week=i, date=f"{27 + i if i < 5 else i - 4:02d}/{12 if i < 5 else 1:02d}") for i in range(7)]
CASES += [base | dict(hour=h, minute=m) for h, m in (("00", "00"), ("09", "41"), ("23", "59"))]
CASES += [base | dict(battery=str(v), mode="r" if v < 20 else "n") for v in (0, 1, 9, 10, 19, 20, 21, 99, 100)]
CASES += [base | dict(battery=str(v), mode="y") for v in (0, 5, 19, 20, 100)]

DATA = """c => { window.__c = c; simData = n => ({ timeHour: +c.hour, timeMinute: +c.minute, miscTimeSection: c.section,
  dateWeek: c.week, dateDay: +c.date.slice(0, 2), dateMonth: +c.date.slice(3), systemStatusBattery: +c.battery,
  systemStatusCharge: c.mode == 'y' ? 1 : 0 })[n]; }"""


def native(path):
    """Draw the always-on screen from the bytes in the file: WED 30/12, 17:20."""
    d = path.read_bytes()
    u = lambda o: struct.unpack_from("<I", d, o)[0]
    face = 0xA8 + 0x58
    def table(kind):
        n, at = u(face + 8 + 8 * kind), u(face + 12 + 8 * kind)
        return [d[u(at + 16 * i + 8):][:u(at + 16 * i + 12)] for i in range(n)]
    def images(block):
        n, w, h = max(1, block[1]), *struct.unpack_from("<HH", block, 4)
        size = 1024 + w * h
        out = []
        for i in range(n):
            p = np.frombuffer(block, np.uint8, size, 12 + i * size)
            out.append(Image.fromarray(p[:1024].reshape(256, 4)[p[1024:]].reshape(h, w, 4)[..., [2, 1, 0, 3]]))
        return out
    lists, singles, widgets = [images(x) for x in table(3)], [images(x) for x in table(2)], table(7)
    value = {b.HOUR: 17, b.MINUTE: 20, b.WEEKDAY: 3, b.DAY: 30, b.MONTH: 12}
    w, h = images(d[u(0x20):])[0].size
    c = Image.new("RGBA", (w, h), "black")
    for e in table(0):
        ref, x, y = struct.unpack_from("<IHH", e)
        kind, i = ref >> 24, ref & 0xFFFFFF
        if kind == 2:
            c.alpha_composite(singles[i][0], (x, y)); continue
        p = widgets[i]; v = value[tuple(p[:2])]; ims = lists[struct.unpack_from("<I", p, 8)[0] & 0xFFFFFF]
        for im in ([ims[v]] if p[3] == 0x20 else [ims[v // 10], ims[v % 10]]):
            assert x + im.width <= w and y + im.height <= h, "always-on image leaves the screen"
            c.alpha_composite(im, (x, y)); x += im.width
    return c


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=VIEWER))
threading.Thread(target=server.serve_forever, daemon=True).start()
failed = 0
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=BROWSER)
    pages = {}
    for name, screen in b.SCREENS.items():
        page = browser.new_page(); pages[name] = page
        page.goto(f"http://127.0.0.1:{server.server_port}/index.html"); page.wait_for_function("typeof SHIM == 'string' && SHIM.length > 0")
        page.evaluate(DATA, base)
        raw = base64.b64encode((DIST / f"horizon-{name}.face").read_bytes()).decode()
        page.evaluate("async ([s, k]) => openFace(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer, `x_${k}.face`)", [raw, DEVICE[name]])
        assert page.evaluate("[dev.w, dev.h]") == [screen["w"], screen["h"]]
    for name, screen in b.SCREENS.items():
        page = pages[name]
        a, sky, _ = b.artwork(screen); sky, y0 = b.crop_rows(sky)
        worst = 0
        for c in CASES:
            page.evaluate(DATA, c); page.wait_for_timeout(330)  # the simulator polls data every 200 ms
            url = page.evaluate("cv.toDataURL()")
            got = Image.open(io.BytesIO(base64.b64decode(url.split(",")[1]))).convert("RGB")
            want = b.compose(screen, a, sky, y0, **c).convert("RGB")
            diff = np.abs(np.asarray(got).astype(int) - np.asarray(want).astype(int)).max(2)
            # ignore the few corner pixels of the battery fill, which the two draw differently
            bad = int((diff > 24).sum()); worst = max(worst, bad)
            if bad > 12:
                failed += 1; print("FAIL", name, c, bad); got.save(ROOT / "dist" / f"fail-{failed}.png")
        problems = page.evaluate("[...document.querySelectorAll('#log > *')].map(e => e.textContent)")
        problems = [t for t in problems if "Running" not in t]
        switch = page.evaluate("$('switchCheck').textContent")
        native(DIST / f"horizon-{name}.face").save(ROOT / "dist" / f"always-on-{name}.png")
        print(f"{name}: {len(CASES)} states, worst mismatch {worst} px, simulator messages {problems}, {switch.strip()}")
        failed += len(problems)
    browser.close()
sys.exit(bool(failed))
