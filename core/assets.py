"""Arayüz için placeholder görseller (gerçek thumbnail'ler sonra yt-dlp'den gelir)."""
from __future__ import annotations

from PIL import Image, ImageDraw


def placeholder_thumb(w: int = 76, h: int = 44, tint=(40, 46, 58)) -> Image.Image:
    """16:9 köşeleri yuvarlatılmış, ortasında play üçgeni olan gri bir kare."""
    scale = 3
    W, H = w * scale, h * scale
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = 10 * scale
    # arka plan (dikey degrade hissi için iki ton)
    top = tuple(min(255, c + 14) for c in tint)
    for y in range(H):
        t = y / H
        col = tuple(int(top[i] * (1 - t) + tint[i] * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=col + (255,))
    # yuvarlak köşe maskesi
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], r, fill=255)
    img.putalpha(mask)
    # play üçgeni
    d = ImageDraw.Draw(img)
    cx, cy = W // 2, H // 2
    s = 13 * scale
    d.polygon([(cx - s // 2, cy - s), (cx - s // 2, cy + s), (cx + s, cy)],
              fill=(255, 255, 255, 150))
    return img.resize((w, h), Image.LANCZOS)
