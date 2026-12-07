"""Create the public DEMO sample videos/images shown to everyone (not user data)."""
import os
import tempfile

from PIL import Image, ImageDraw

from . import media_tools as mt

SAMPLES = [
    ("sample_vertical_9x16", "9:16", ("VASU AI STUDIO", "Sample DEMO clip (9:16)")),
    ("sample_landscape_16x9", "16:9", ("VASU AI STUDIO", "Sample DEMO clip (16:9)")),
    ("sample_square_1x1", "1:1", ("VASU AI STUDIO", "Sample DEMO clip (1:1)")),
]


def _background(path, size, hue):
    w, h = size
    im = Image.new("RGB", size)
    px = im.load()
    for y in range(h):
        for x in range(0, w):
            t = (x / w + y / h) / 2
            px[x, y] = (int(20 + 90 * t * hue[0]), int(10 + 40 * t * hue[1]), int(50 + 160 * t * hue[2]))
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([w * 0.55, h * 0.1, w * 1.05, h * 0.1 + w * 0.5], fill=(167, 139, 250, 60))
    d.ellipse([-w * 0.2, h * 0.65, w * 0.5, h * 0.65 + w * 0.7], fill=(99, 102, 241, 50))
    im.save(path)


def make_samples(dest_dir):
    os.makedirs(dest_dir, exist_ok=True)
    made = []
    for i, (name, aspect, (title, sub)) in enumerate(SAMPLES):
        size = mt.ASPECTS[aspect]
        with tempfile.TemporaryDirectory() as tmp:
            bg = os.path.join(tmp, "bg.png")
            _background(bg, size, [(1, 1, 1), (1.3, 0.6, 1), (0.8, 1, 1.2)][i])
            card = mt.text_card(os.path.join(tmp, "card.png"), size, title, sub, footer="DEMO sample - not AI generated")
            mt.fit_image(card, os.path.join(tmp, "fit.png"), size, banner="DEMO")
            clip = mt.image_to_clip(os.path.join(tmp, "fit.png"), os.path.join(dest_dir, f"{name}.mp4"), size, seconds=4)
            made.append(clip)
    return made
