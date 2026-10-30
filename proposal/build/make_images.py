"""P10: crop and compress the proposal images for the deck (writes proposal/build/img/, not committed).
Screenshots are cropped to the dashboard's main panel (no sidebar) and stored as palette PNGs so text stays sharp and small."""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
A = ROOT / "proposal" / "assets"
SS = A / "screenshots"
OUT = Path(__file__).resolve().parent / "img"

CROPS = {  # name: (source, (left, top, right, bottom) or None, max width px)
    "hero_te":    (SS / "p9a_case_view_evidence.png",   (375, 60, 1425, 1120), None),
    "evidence":   (SS / "p11_case_english.png",         (375, 530, 1425, 1062), None),
    "legal":      (SS / "p10_case_legal.png",           (375, 545, 1425, 1362), None),
    "summary":    (SS / "p10_case_summary.png",         (375, 455, 1425, 1230), None),
    "draft":      (SS / "p9c_draft_chargesheet_en.png", (378, 578, 1000, 1340), None),
    "ask_si":     (SS / "p9c_ask_si.png",               (375, 62, 1425, 852), None),
    "ask_hq":     (SS / "p9c_ask_hq.png",               (375, 62, 1425, 852), None),
    "hotspots":   (SS / "p9a_hotspots.png",             (380, 300, 1420, 948), None),
    "review":     (SS / "p9a_review_queue.png",         (380, 402, 1420, 1042), None),
    "si_blocked": (SS / "p9a_si_blocked.png",           (375, 60, 1425, 475), None),
    "audit":      (SS / "p9a_audit_log.png",            (375, 172, 1425, 500), None),
    "network":    (A / "network_N5.png",                (0, 100, 2400, 1350), 2000),
    "risk":       (A / "risk_metrics.png",              None, 1800),
    "arch":       (A / "architecture-simple.png",       None, 2400),
}


def main():
    OUT.mkdir(exist_ok=True)
    total = 0
    for name, (src, box, maxw) in CROPS.items():
        im = Image.open(src).convert("RGB")
        if box:
            im = im.crop(box)
        if maxw and im.width > maxw:
            im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
        q = im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        p = OUT / f"{name}.png"
        q.save(p, optimize=True)
        total += p.stat().st_size
        print(f"{name:11s} {im.width}x{im.height}  {p.stat().st_size // 1024} KB")
    print(f"total {total // 1024} KB")


if __name__ == "__main__":
    main()
