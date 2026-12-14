"""Uygulama ikonunu uretir: build/katla.ico ve docs/ikon.png."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 256
ROOT = Path(__file__).resolve().parent.parent

img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(layer)

# dikey gradyan: #4EA8FF -> #A78BFA
for y in range(SIZE):
    t = y / (SIZE - 1)
    r = int(0x4E + (0xA7 - 0x4E) * t)
    g = int(0xA8 + (0x8B - 0xA8) * t)
    b = int(0xFF + (0xFA - 0xFF) * t)
    draw.line([(0, y), (SIZE, y)], fill=(r, g, b, 255))

mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=58, fill=255)
img.paste(layer, (0, 0), mask)

draw = ImageDraw.Draw(img)
font = None
for path in (r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
    try:
        font = ImageFont.truetype(path, 148)
        break
    except OSError:
        continue
if font is None:
    font = ImageFont.load_default()

text = "K"
box = draw.textbbox((0, 0), text, font=font)
w, h = box[2] - box[0], box[3] - box[1]
draw.text(((SIZE - w) / 2 - box[0], (SIZE - h) / 2 - box[1] - 8), text,
          font=font, fill=(4, 18, 31, 255))

(ROOT / "build").mkdir(exist_ok=True)
(ROOT / "docs").mkdir(exist_ok=True)
img.save(ROOT / "build" / "katla.ico",
         sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.save(ROOT / "docs" / "ikon.png")
print("ikon yazildi:", ROOT / "build" / "katla.ico")
