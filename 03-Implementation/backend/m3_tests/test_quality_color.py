import numpy as np
from PIL import Image, ImageFilter
from m3_cv.color import dominant_color_family, hsv_to_family
from m3_cv.quality import blur_score, quality_report


def _product(rgb, size=(60, 80)):
    im = Image.new("RGB", size, (255, 255, 255))
    px = im.load()
    for x in range(15, 45):
        for y in range(15, 65):
            px[x, y] = rgb
    return im


def _textured(size=(60, 80), seed=0):
    rng = np.random.default_rng(seed)
    return Image.fromarray(rng.integers(40, 200, (size[1], size[0], 3), dtype=np.uint8))


def test_blur_flag_fires_on_blurred_image_only():
    sharp = _textured()
    blurred = sharp.filter(ImageFilter.GaussianBlur(4))
    assert blur_score(sharp) > blur_score(blurred) * 5
    cfg = {"blur_var_min": (blur_score(sharp) + blur_score(blurred)) / 2}
    assert "BLURRY" in quality_report(blurred, cfg)["flags"]
    assert "BLURRY" not in quality_report(sharp, cfg)["flags"]


def test_low_resolution_flag():
    assert "LOW_RESOLUTION" in quality_report(Image.new("RGB", (20, 20), (120, 120, 120)))["flags"]


def test_white_product_on_white_background_is_not_too_bright():
    assert "TOO_BRIGHT" not in quality_report(Image.new("RGB", (60, 80), (255, 255, 255)))["flags"]


def test_dark_product_flag():
    assert "TOO_DARK" in quality_report(_product((10, 10, 10)))["flags"]


def test_hsv_rules_basic_families():
    cases = {"black": (0, 0, 0.05), "white": (0, 0.02, 0.97), "grey_silver": (0, 0.03, 0.55),
             "red": (0, 0.9, 0.8), "green": (120, 0.8, 0.6), "blue": (220, 0.8, 0.7),
             "purple": (280, 0.6, 0.6), "brown": (25, 0.7, 0.4), "orange": (25, 0.9, 0.95)}
    for fam, (h, s, v) in cases.items():
        assert hsv_to_family(h, s, v) == fam, fam


def test_dominant_color_ignores_white_background():
    fam, share = dominant_color_family(_product((200, 20, 20)))
    assert fam == "red" and share > 0.5
    assert dominant_color_family(_product((20, 60, 200)))[0] == "blue"
