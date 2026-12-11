"""Draws the PhotoSeek icon (icon.ico + icon.png). Run: python assets/make_icon.py"""
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
K = 4                      # supersampling for smooth edges
S = 256 * K


def s(*v):
    return tuple(int(x * K) for x in v)


def gradient(top, bottom):
    g = Image.new("RGB", (1, S))
    for y in range(S):
        t = y / (S - 1)
        g.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return g.resize((S, S))


mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle(s(10, 10, 246, 246), radius=58 * K, fill=255)
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
im.paste(gradient((92, 150, 255), (44, 88, 204)), (0, 0), mask)
d = ImageDraw.Draw(im)

# photo card
d.rounded_rectangle(s(46, 66, 196, 180), radius=16 * K, fill=(255, 255, 255, 255))
d.rounded_rectangle(s(56, 76, 186, 170), radius=9 * K, fill=(214, 229, 255, 255))
d.polygon([s(56, 170), s(98, 116), s(128, 150), s(150, 130), s(186, 170)], fill=(70, 120, 225, 255))
d.ellipse(s(146, 86, 168, 108), fill=(255, 196, 61, 255))

# magnifier
d.line([s(176, 176), s(214, 214)], fill=(18, 22, 34, 255), width=24 * K)
d.ellipse(s(202, 202, 226, 226), fill=(18, 22, 34, 255))
d.ellipse(s(108, 108, 196, 196), fill=(18, 22, 34, 255))
d.ellipse(s(122, 122, 182, 182), fill=(235, 243, 255, 255))
d.arc(s(130, 130, 174, 174), 190, 260, fill=(150, 185, 255, 255), width=5 * K)

im = im.resize((256, 256), Image.LANCZOS)
im.save(HERE / "icon.png")
im.save(HERE / "icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
print("icon written")
