# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.6: draw the BrigadeOS app icon: a plain tall white chef's toque on blue, thin pleat
lines. Drawn big and scaled down so every size stays clean. Run: python3 tools/make_icon.py"""
import os
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "..", "brigadeos", "assets", "icon")
SIZES = [16, 24, 32, 48, 64, 128, 256, 512]
BLUE = (31, 95, 168, 255)          # BrigadeOS blue
WHITE = (255, 255, 255, 255)
PLEAT = (196, 210, 228, 255)       # thin, soft pleat lines
SHADE = (226, 233, 242, 255)       # the band under the puff


def draw(S=1024):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=BLUE)
    cx = S // 2
    # tall band (the body of the hat)
    bw, top, bottom = int(S * 0.40), int(S * 0.40), int(S * 0.80)
    d.rounded_rectangle([cx - bw // 2, top, cx + bw // 2, bottom], radius=int(S * 0.03),
                        fill=WHITE)
    # the puff: three overlapping rounds, middle one tallest
    r_mid, r_side = int(S * 0.19), int(S * 0.15)
    d.ellipse([cx - r_mid, int(S * 0.15), cx + r_mid, int(S * 0.15) + 2 * r_mid], fill=WHITE)
    for sx in (-1, 1):
        ox = cx + sx * int(S * 0.17)
        oy = int(S * 0.27)
        d.ellipse([ox - r_side, oy, ox + r_side, oy + 2 * r_side], fill=WHITE)
    # fill the gap between the puff and the band so the outline is smooth
    d.rectangle([cx - bw // 2, int(S * 0.40), cx + bw // 2, int(S * 0.48)], fill=WHITE)
    # headband line near the bottom
    hb = int(S * 0.70)
    d.rectangle([cx - bw // 2, hb, cx + bw // 2, hb + max(2, int(S * 0.012))], fill=SHADE)
    # thin pleat lines on the band (between the puff and the headband)
    lw = max(1, int(S * 0.008))
    for k in (-2, -1, 0, 1, 2):
        x = cx + k * int(bw / 6)
        d.line([x, int(S * 0.50), x, hb - int(S * 0.02)], fill=PLEAT, width=lw)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    big = draw(1024)
    for s in SIZES:
        big.resize((s, s), Image.LANCZOS).save(os.path.join(OUT, f"brigadeos-{s}.png"))
    big.resize((256, 256), Image.LANCZOS).save(
        os.path.join(OUT, "brigadeos.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                                   (64, 64), (128, 128), (256, 256)])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
