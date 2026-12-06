from pathlib import Path

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from pipeline import stickers  # noqa: E402


def write(path, img):
    cv2.imwrite(str(path), img)
    return path


def disc_on(bg, size=300, r=70, colour=(40, 120, 220), alpha=True):
    """A coloured disc on a flat background colour, optionally with a black ring around a white inside."""
    img = np.full((size, size, 3), bg, np.uint8)
    cv2.circle(img, (size // 2, size // 2), r, colour, -1)
    return img


def test_the_background_is_cut_away_and_the_logo_kept(tmp_path):
    src = write(tmp_path / "logo.png", disc_on((245, 245, 245)))
    out = stickers.make_sticker(src, tmp_path / "s.png")
    s = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    assert s.shape == (stickers.CANVAS, stickers.CANVAS, 4)
    c = stickers.CANVAS // 2
    assert s[0, 0, 3] == 0 and s[-1, -1, 3] == 0  # the corners are transparent
    assert s[c, c, 3] == 255 and s[c, c, :3].tolist() == [40, 120, 220]  # the logo's own colour, untouched
    # The telling spot: inside the logo's bounding box but outside its shape (the corner of the grey square it came on).
    off = round(0.45 * stickers.FILL * stickers.CANVAS)
    assert s[c - off, c - off, 3] < 60, "the grey square the logo came on is still there"


def test_a_white_border_surrounds_the_shape(tmp_path):
    out = stickers.make_sticker(write(tmp_path / "logo.png", disc_on((245, 245, 245))), tmp_path / "s.png")
    s = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    c = stickers.CANVAS // 2
    logo_r = stickers.FILL * stickers.CANVAS / 2  # the disc is the whole logo, so it spans FILL of the canvas
    border = stickers.BORDER * stickers.CANVAS
    ring = s[c, round(c + logo_r + border * 0.5)]  # halfway through the border
    assert ring[3] > 240 and (ring[:3] > 240).all()  # opaque white
    outside = s[c, round(c + logo_r + border * 2.2)]
    assert outside[3] < 120  # beyond the border (and its faint shadow) it is see-through again


def test_white_inside_the_logo_is_kept_not_treated_as_background(tmp_path):
    img = np.full((300, 300, 3), 255, np.uint8)  # a white page
    cv2.circle(img, (150, 150), 100, (0, 0, 0), -1)  # a black cube-like shape ...
    cv2.circle(img, (150, 150), 55, (255, 255, 255), -1)  # ... with a white face inside it
    s = cv2.imread(str(stickers.make_sticker(write(tmp_path / "n.png", img), tmp_path / "s.png")), cv2.IMREAD_UNCHANGED)
    c = stickers.CANVAS // 2
    assert s[c, c, 3] == 255 and (s[c, c, :3] == 255).all()  # the white inside is opaque, not a hole
    assert s[2, 2, 3] == 0  # the white page outside is gone


def test_a_logo_with_real_transparency_uses_its_own_shape(tmp_path):
    rgba = np.zeros((200, 200, 4), np.uint8)
    cv2.rectangle(rgba, (40, 40), (160, 160), (200, 80, 20, 255), -1)  # an opaque square, transparent all round
    s = cv2.imread(str(stickers.make_sticker(write(tmp_path / "t.png", rgba), tmp_path / "s.png")), cv2.IMREAD_UNCHANGED)
    c = stickers.CANVAS // 2
    assert s[c, c, 3] == 255 and s[c, c, :3].tolist() == [200, 80, 20] and s[0, 0, 3] == 0


def test_an_image_that_is_all_background_is_refused(tmp_path):
    flat = write(tmp_path / "flat.png", np.full((100, 100, 3), 250, np.uint8))
    with pytest.raises(ValueError, match="no logo shape"):
        stickers.make_sticker(flat, tmp_path / "s.png")
    with pytest.raises(ValueError, match="can't read"):
        stickers.make_sticker(tmp_path / "missing.png", tmp_path / "s.png")


def test_names_are_tidy():
    assert stickers.sticker_name(Path("Notion-logo.webp")) == "notion-logo-sticker.png"
    assert stickers.sticker_name(Path("My Cool Icon (1).PNG")) == "my-cool-icon-1-sticker.png"
