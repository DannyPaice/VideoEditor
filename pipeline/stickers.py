"""Turn a logo or icon into a die-cut sticker: the shape cut out of its background, a white border all round it, and a
soft shadow, on a transparent square. These are drawn bare (no card) by the renderer, like the Grok Bot characters.

Logos arrive every way: with real transparency (Google Calendar), on an opaque off-white square (Gmail), or on a
semi-transparent white one (Notion). The background is whatever is connected to the image's edges and is near the
corner colour (or is transparent), so white that is *inside* the logo (a Notion cube's faces) is kept.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

CANVAS = 512  # output size in pixels
FILL = 0.62  # the logo (without its border) takes this share of the canvas, close to how big the characters look
BORDER = 0.035  # white border width as a share of the canvas
TOLERANCE = 18  # how far from the corner colour still counts as background (0-255 per channel)


def foreground(rgba: np.ndarray, tolerance: int = TOLERANCE) -> np.ndarray:
    """Boolean mask of the logo itself: not transparent, and not the background connected to the image edge."""
    import cv2

    h, w = rgba.shape[:2]
    alpha = rgba[..., 3]
    solid = alpha > 16
    # Composite on white, so a semi-transparent white square reads as the white it looks like.
    a = (alpha.astype(np.float32) / 255)[..., None]
    rgb = (rgba[..., :3].astype(np.float32) * a + 255 * (1 - a)).astype(np.uint8)
    bg = np.zeros((h, w), np.uint8)
    if solid.mean() > 0.995 or (rgb[0, 0] > 200).all():  # an opaque or white-cornered image: flood from the edges
        flood = np.zeros((h + 2, w + 2), np.uint8)
        work = rgb.copy()
        corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
        for x, y in corners:
            if flood[y + 1, x + 1] == 0:
                cv2.floodFill(work, flood, (x, y), (0, 0, 0), (tolerance,) * 3, (tolerance,) * 3,
                              cv2.FLOODFILL_MASK_ONLY | (255 << 8) | 8)
        bg = flood[1:-1, 1:-1]
    fg = (bg == 0) & solid
    # Drop specks the flood fill left (JPEG-ish fringes) and close pinholes.
    fg = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)).astype(bool)


def make_sticker(src: Path, out: Path, border: float = BORDER, canvas: int = CANVAS, fill: float = FILL) -> Path:
    """Write the sticker as an RGBA PNG at `out`. Raises ValueError if no logo shape can be found in `src`."""
    import cv2

    img = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"can't read {src}")
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.shape[2] == 3:
        img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
    mask = foreground(img)
    if mask.sum() < 0.01 * mask.size:
        raise ValueError(f"found no logo shape in {src.name} (is it all background?)")
    ys, xs = np.where(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop, cmask = img[y0:y1, x0:x1], mask[y0:y1, x0:x1]
    scale = fill * canvas / max(crop.shape[:2])
    size = (max(1, round(crop.shape[1] * scale)), max(1, round(crop.shape[0] * scale)))
    crop = cv2.resize(crop, size, interpolation=cv2.INTER_AREA)
    # Soft-edged alpha from the mask, made at the output size so the edge is anti-aliased once.
    soft = cv2.GaussianBlur(cv2.resize(cmask.astype(np.float32), size, interpolation=cv2.INTER_AREA), (3, 3), 0)

    layer = np.zeros((canvas, canvas, 4), np.float32)
    ox, oy = (canvas - size[0]) // 2, (canvas - size[1]) // 2
    logo_alpha = np.zeros((canvas, canvas), np.float32)
    logo_alpha[oy:oy + size[1], ox:ox + size[0]] = soft
    rgb = np.zeros((canvas, canvas, 3), np.float32)
    rgb[oy:oy + size[1], ox:ox + size[0]] = crop[..., :3]

    r = max(2, round(border * canvas))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    outline = cv2.GaussianBlur(cv2.dilate((logo_alpha > 0.05).astype(np.float32), kernel), (3, 3), 0)
    shadow = cv2.GaussianBlur(np.roll(outline, round(canvas * 0.012), axis=0), (0, 0), canvas * 0.012) * 0.35

    # Back to front: shadow, white border, logo.
    out_rgb = np.zeros((canvas, canvas, 3), np.float32)
    out_a = shadow
    for colour, alpha in (((255, 255, 255), outline), (None, logo_alpha)):
        c = np.array(colour, np.float32) if colour is not None else rgb
        total = alpha + out_a * (1 - alpha)
        safe = np.where(total > 1e-6, total, 1)[..., None]
        out_rgb = (c * alpha[..., None] + out_rgb * (out_a * (1 - alpha))[..., None]) / safe
        out_a = total
    layer[..., :3], layer[..., 3] = out_rgb, out_a
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), _to_bgra(layer))
    return out


def _to_bgra(layer: np.ndarray) -> np.ndarray:
    """Float colour (0-255, already in OpenCV's B,G,R order) + alpha (0-1) to the uint8 BGRA that OpenCV writes."""
    out = np.empty(layer.shape, np.uint8)
    out[..., :3] = np.clip(layer[..., :3], 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(layer[..., 3] * 255, 0, 255).astype(np.uint8)
    return out


def sticker_name(src: Path) -> str:
    """'Notion-logo.webp' -> 'notion-logo-sticker.png' (lower-case, hyphens)."""
    stem = re.sub(r"[^a-z0-9]+", "-", src.stem.lower()).strip("-")
    return f"{stem}-sticker.png"
