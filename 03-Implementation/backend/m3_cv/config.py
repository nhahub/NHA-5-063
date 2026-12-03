"""Shared constants. Label vocabularies follow DATA_DICTIONARY.md (master_5, colour_family)."""
from __future__ import annotations

SEED = 42

# Type head = engineered five-class target `master_5` (Master 5).
MASTER_5 = ["accessories", "apparel", "footwear", "personal care", "other"]

# 15 colour families exist in the data. `unknown` and `multi` are NEUTRAL families:
# they are excluded from colour supervision/evaluation (they give no clear colour
# contradiction), so the colour head has 13 classes.
COLOUR_FAMILIES_ALL = [
    "black", "white", "grey_silver", "blue", "brown", "beige_nude", "red", "pink",
    "purple", "green", "yellow", "orange", "gold", "multi", "unknown",
]
NEUTRAL_COLOURS = {"multi", "unknown"}
COLOUR_FAMILIES = [c for c in COLOUR_FAMILIES_ALL if c not in NEUTRAL_COLOURS]

UNDETERMINED = "UNDETERMINED"  # abstention token; never counted as a correct prediction

# Column names (cleaned split CSVs)
COL_ID = "id"
COL_IMAGE = "image_path"
COL_TYPE = "master_5"
COL_COLOUR = "colour_family"

# Image-flag vocabulary emitted in VisualEvidence.image_flags
FLAG_LOW_RES = "LOW_RESOLUTION"
FLAG_BLUR = "BLURRY"
FLAG_DARK = "TOO_DARK"
FLAG_BRIGHT = "TOO_BRIGHT"
FLAG_LOW_CONF_TYPE = "LOW_CONFIDENCE_TYPE"
FLAG_LOW_CONF_COLOUR = "LOW_CONFIDENCE_COLOR"
FLAG_UNREADABLE = "IMAGE_UNREADABLE"
FLAG_COLOUR_XCHECK = "COLOR_CROSSCHECK_DISAGREES"

# Defaults used only if quality_config.json has not been fitted on train yet.
DEFAULT_QUALITY = {
    "min_side_px": 40,        # source images are small (about 60x80), so this is lenient
    "blur_var_min": 20.0,     # variance of Laplacian on a 128px-high grey image; refit on train
    "dark_mean_max": 35.0,    # foreground mean luminance (0-255)
    "bright_mean_min": 230.0,
    "bright_min_fg_frac": 0.05,
}

# Zero-shot CLIP prompts. Fixed up-front; do NOT tune them on the test split.
CLIP_TYPE_PROMPTS = {
    "accessories": ["a photo of a fashion accessory", "a photo of a bag, watch, belt, wallet or jewellery"],
    "apparel": ["a photo of a clothing item", "a photo of a shirt, dress, trousers or jacket"],
    "footwear": ["a photo of shoes", "a photo of sandals, sneakers, heels or boots"],
    "personal care": ["a photo of a personal care product", "a photo of perfume, cosmetics or skincare"],
    "other": ["a photo of a household or miscellaneous product", "a photo of a home decor item"],
}
CLIP_COLOUR_PROMPT = "a photo of a {} coloured fashion product"
CLIP_COLOUR_WORDS = {
    "black": "black", "white": "white", "grey_silver": "grey or silver", "blue": "blue",
    "brown": "brown", "beige_nude": "beige", "red": "red", "pink": "pink",
    "purple": "purple", "green": "green", "yellow": "yellow", "orange": "orange", "gold": "gold",
}
