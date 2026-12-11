"""Make the hero images from an app screenshot (1920 x 1216, Home screen).

    python scripts/hero-images.py design/figures/dashboard-home-hq-1920-en.png

Writes src/img/dashboard-{960,1280,1920}.webp (desktop and tablet) and
src/img/dashboard-mobile-{640,960}.webp (a readable crop for phones), then run npm run build.
Also writes design/figures/screen-home-hq.webp, the screen for the optional laptop render (design/figures/laptop.html).
Needs Pillow (pip install pillow).

The current screenshot still carries the leftover "Department test data" badge, so the badge area
is painted white (see the brief: the corrected set is pending). When the corrected screenshot
arrives, set MASK_BADGE = False and run this again.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

MASK_BADGE = True
BADGE_BOX = (1128, 12, 1348, 60)      # top bar, between search and language switch
DESKTOP_CROP = (0, 0, 1920, 1136)     # drops the footer line under the screen
MOBILE_CROP = (310, 72, 1270, 842)    # title, filters, first counts and the monthly chart

src = Path(sys.argv[1] if len(sys.argv) > 1 else "design/figures/dashboard-home-hq-1920-en.png")
out = Path("src/img")
im = Image.open(src).convert("RGB")
if im.size != (1920, 1216):
    sys.exit(f"Expected a 1920 x 1216 screenshot, got {im.size[0]} x {im.size[1]}")
if MASK_BADGE:
    ImageDraw.Draw(im).rectangle(BADGE_BOX, fill=(255, 255, 255))

full = im.crop(DESKTOP_CROP)
for w in (1920, 1280, 960):
    full.resize((w, round(full.height * w / full.width)), Image.LANCZOS).save(out / f"dashboard-{w}.webp", "WEBP", quality=82, method=6)
mob = im.crop(MOBILE_CROP)
mob.save(out / "dashboard-mobile-960.webp", "WEBP", quality=82, method=6)
mob.resize((640, round(mob.height * 640 / mob.width)), Image.LANCZOS).save(out / "dashboard-mobile-640.webp", "WEBP", quality=82, method=6)
full.save(Path("design/figures") / "screen-home-hq.webp", "WEBP", quality=90, method=6)
print("Wrote hero images to", out)
