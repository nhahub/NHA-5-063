"""Static vocabulary shared by the presenters and screens.

Everything here is presentation data: display labels, plain-language explanations for the
backend reason codes, and the seller-category set. No business rules live in the UI; routing,
severity and review states always come from the service response.
"""
from __future__ import annotations

# Seller-stated categories. The values are the canonical master classes the backend resolves
# (data/mapping/target_labels.csv); the labels are what the seller sees.
CATEGORIES: tuple[tuple[str, str], ...] = (
    ("Accessories", "accessories"),
    ("Apparel", "apparel"),
    ("Footwear", "footwear"),
    ("Personal care", "personal care"),
    ("Other", "other"),
)
CATEGORY_LABELS = {value: label for label, value in CATEGORIES}

ATTRIBUTE_ORDER = ("PRODUCT_TYPE", "COLOR")
ATTRIBUTE_LABELS = {"PRODUCT_TYPE": "Product type", "COLOR": "Color"}
ATTRIBUTE_NOUNS = {"PRODUCT_TYPE": "product type", "COLOR": "color"}

# Mismatch statuses as the seller reads them (text, never color alone).
STATUS_LABELS = {
    "MATCH": "Consistent",
    "MISMATCH": "Possible mismatch",
    "MISSING": "Not stated",
    "UNDETERMINED": "Uncertain",
}

SEVERITY_LABELS = {
    "NONE": "None",
    "MINOR": "Minor",
    "MAJOR": "Major",
    "CRITICAL": "Critical",
    "UNKNOWN": "Not assigned",
}
SEVERITY_RANK = {"NONE": 0, "UNKNOWN": 0, "MINOR": 1, "MAJOR": 2, "CRITICAL": 3}

INCONSISTENCY_LABELS = {
    "NONE": "None",
    "SINGLE_ATTRIBUTE": "Single attribute",
    "MULTI_ATTRIBUTE": "Multiple attributes",
    "UNDETERMINED": "Undetermined",
}

# HIGH_PRIORITY is shown as "High priority" until the FRS terminology is approved.
QUEUE_LABELS = {
    "READY": "Ready (review label only)",
    "NEEDS_REVIEW": "Needs review",
    "HIGH_PRIORITY": "High priority",
}

REASON_EXPLANATIONS = {
    "TYPE_CONFLICT": "The product type read from the image differs from the type claimed in the title.",
    "COLOR_CONFLICT": "The color read from the image differs from the color claimed in the title.",
    "TYPE_MATCH": "The image and the title agree on the product type.",
    "COLOR_MATCH": "The image and the title agree on the color.",
    "TEXT_CLAIM_ABSENT": "The listing text does not state this attribute, so there is nothing to compare.",
    "TEXT_CLAIM_UNCERTAIN": "The title wording is ambiguous, unmapped or cannot be normalized to a supported claim. An image prediction may still be available.",
    "UNSUPPORTED_CATEGORY": "The category or scope could not be resolved by the service. Review the category and available image evidence.",
    "IMAGE_SCOPE_DISAGREEMENT": "Visual scope readers disagree. The model candidate is retained, but a product-type comparison is not confirmed.",
    "IMAGE_PREDICTION_UNKNOWN": "The model did not produce a usable reading for this attribute. No match or mismatch is inferred.",
    "LOW_CONFIDENCE": "Model confidence is below the review threshold. No match or mismatch is inferred.",
    "PROVIDER_FAILURE": "A processing step failed. This is a service issue, not a mismatch finding.",
}

DISPLAY_VALUES = {
    "grey_silver": "Grey / silver",
    "beige_nude": "Beige / nude",
    "multi": "Multicolor",
}

IMAGE_ERROR_CODES = frozenset({"INVALID_IMAGE", "IMAGE_TOO_LARGE", "UNSUPPORTED_IMAGE_MEDIA_TYPE"})
ALLOWED_IMAGE_TYPES = ("jpg", "jpeg", "png")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_TITLE_CHARS = 300
MAX_DESCRIPTION_CHARS = 2000

CONFIDENCE_NOTE = "Confidence is the model's score, not verified correctness."


def format_value(value: str | None) -> str | None:
    """Turn a canonical label such as ``grey_silver`` into display text."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text in DISPLAY_VALUES:
        return DISPLAY_VALUES[text]
    text = text.replace("_", " ")
    return text[0].upper() + text[1:]


def humanize_code(code: str) -> str:
    return code.replace("_", " ").capitalize()
