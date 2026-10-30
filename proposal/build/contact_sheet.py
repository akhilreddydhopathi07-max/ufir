"""P10: contact sheet of the rendered deck (all slides as numbered thumbnails).
Usage: python3 proposal/build/contact_sheet.py <dir with slide-NN.jpg> proposal/assets/deck_contact_sheet.png"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

src, out = Path(sys.argv[1]), Path(sys.argv[2])
files = sorted(src.glob("slide-*.jpg"))
cols, tw, pad, lab = 4, 560, 24, 34
th = round(tw * 7.5 / 13.333)
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + pad + lab) + pad + 60), "white")
d = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf", 22)
    big = ImageFont.truetype("/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf", 30)
except OSError:
    font = big = ImageFont.load_default()
d.text((pad, 18), f"u-FIR · CittaAI proposal — {len(files)} slides", fill=(18, 53, 91), font=big)
for i, f in enumerate(files):
    r, c = divmod(i, cols)
    x, y = pad + c * (tw + pad), 60 + pad + r * (th + pad + lab)
    im = Image.open(f).convert("RGB").resize((tw, th), Image.LANCZOS)
    sheet.paste(im, (x, y + lab))
    d.rectangle([x - 1, y + lab - 1, x + tw, y + lab + th], outline=(208, 215, 222))
    n = i + 1
    name = {len(files) - 1: "Appendix A", len(files): "Appendix B"}.get(n, f"Slide {n}")
    d.text((x, y + 4), name, fill=(18, 53, 91), font=font)
sheet.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(out, optimize=True)
print(out, sheet.size, out.stat().st_size // 1024, "KB")
