"""Re-render the three role figures (needs: npm i -D three, pip install playwright pillow, python -m playwright install chromium).

From the project root:
    python -m http.server 8790        (in one terminal)
    python design/figures/render.py   (in another)

Writes src/img/role-*.webp and trust-officer*.webp (1x and -2x), then run npm run build.
Add --laptop to also render the optional hero laptop (hero-laptop-*.webp; not used by the page today).
"""
import sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

NAMES = {"si": "role-sub-inspector", "district": "role-district-officer", "hq": "role-headquarters"}
out = Path("src/img")
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
    for s, name in NAMES.items():
        pg = b.new_page(viewport={"width": 1400, "height": 1260})
        pg.goto(f"http://localhost:8790/design/figures/scene.html?subject={s}&w=1400&h=1260")
        pg.wait_for_function("window.__ready === true", timeout=120000)
        raw = out / f"_{name}.png"
        pg.locator("canvas").screenshot(path=str(raw), omit_background=True)
        pg.close()
        im = Image.open(raw).convert("RGBA")
        l, t, r, bt = im.getbbox()
        im = im.crop((max(0, l - 12), max(0, t - 12), min(im.width, r + 12), bt))  # keep the flat bottom edge
        for h, suffix in ((480, "-2x"), (240, "")):
            im.resize((round(im.width * h / im.height), h), Image.LANCZOS).save(out / f"{name}{suffix}.webp", "WEBP", quality=86, alpha_quality=90, method=6)
        raw.unlink()
        print("wrote", name)
    # centre avatar for the trust section
    pg = b.new_page(viewport={"width": 900, "height": 900})
    pg.goto("http://localhost:8790/design/figures/scene.html?subject=avatar&w=900&h=900")
    pg.wait_for_function("window.__ready === true", timeout=120000)
    raw = out / "_avatar.png"
    pg.locator("canvas").screenshot(path=str(raw), omit_background=True)
    pg.close()
    im = Image.open(raw).convert("RGBA")
    for s, suffix in ((480, "-2x"), (240, "")):
        im.resize((s, s), Image.LANCZOS).save(out / f"trust-officer{suffix}.webp", "WEBP", quality=86, alpha_quality=90, method=6)
    raw.unlink()
    print("wrote trust-officer")
    if "--laptop" not in sys.argv:
        b.close()
        sys.exit(0)
    # optional hero laptop with the app screen (screen texture: design/figures/screen-home-hq.webp)
    pg = b.new_page(viewport={"width": 3000, "height": 1875})
    pg.goto("http://localhost:8790/design/figures/laptop.html?w=3000&h=1875")
    pg.wait_for_function("window.__ready === true", timeout=180000)
    raw = out / "_laptop.png"
    pg.locator("canvas").screenshot(path=str(raw), omit_background=True)
    pg.close()
    im = Image.open(raw).convert("RGBA")
    l, t, r, bt = im.getbbox()
    im = im.crop((max(0, l - 16), max(0, t - 16), min(im.width, r + 16), min(im.height, bt + 16)))
    for w in (1920, 1280, 960, 640):
        im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(out / f"hero-laptop-{w}.webp", "WEBP", quality=84, alpha_quality=90, method=6)
    raw.unlink()
    print("wrote hero-laptop")
    b.close()
