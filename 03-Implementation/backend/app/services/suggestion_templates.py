"""Controlled suggestion templates + display vocabulary (Day 4). Deterministic, no LLM, no regex built from user text.

A template is either
  REPLACEMENT : the engine builds a proposed TITLE by replacing exactly ONE verified source span (no text here), or
  REVIEW_NOTE : a fixed note with placeholders {claimed} / {predicted}, filled by single-pass substitution; the values
                are validated short labels and are never re-scanned as templates.
Template ids carry their version suffix (e.g. COLOR_CONFLICT_REPLACE_V1). Changing wording = new version."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Mapping, Optional

from ..enums import AttributeName, ReasonCode, SuggestionKind

PURPOSES = ("CONFLICT_REPLACE", "CONFLICT_REVIEW", "MISSING_REVIEW")
ALLOWED_PLACEHOLDERS = frozenset({"claimed", "predicted"})
_PLACEHOLDER = re.compile(r"\{(\w+)\}")          # applied ONLY to trusted template text
_ID = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
_CODE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")


class TemplateConfigError(ValueError):
    """Invalid template registry configuration (fails at construction, never at request time)."""


@dataclass(frozen=True)
class SuggestionTemplate:
    template_id: str
    version: str
    attribute: AttributeName
    purpose: str                   # CONFLICT_REPLACE | CONFLICT_REVIEW | MISSING_REVIEW
    reason_code: str
    kind: SuggestionKind
    description: str               # static, human-readable explanation (UI/QA)
    text: str = ""                 # REVIEW_NOTE only


def _t(tid, attr, purpose, reason, kind, desc, text=""):
    return SuggestionTemplate(tid, "1", attr, purpose, reason, kind, desc, text)


P, C = AttributeName.PRODUCT_TYPE, AttributeName.COLOR
R, N = SuggestionKind.REPLACEMENT, SuggestionKind.REVIEW_NOTE
DEFAULT_TEMPLATES: tuple[SuggestionTemplate, ...] = (
    _t("COLOR_CONFLICT_REPLACE_V1", C, "CONFLICT_REPLACE", ReasonCode.COLOR_CONFLICT.value, R,
       "Proposed title with the colour word replaced by the colour suggested by the image evidence. A proposal for human review, not a verified fact."),
    _t("COLOR_CONFLICT_REVIEW_V1", C, "CONFLICT_REVIEW", ReasonCode.COLOR_CONFLICT.value, N,
       "Review note: the title colour and the image evidence disagree.",
       "Review: the title says color '{claimed}', but the image evidence suggests '{predicted}'. Consider checking the product title."),
    _t("TYPE_CONFLICT_REPLACE_V1", P, "CONFLICT_REPLACE", ReasonCode.TYPE_CONFLICT.value, R,
       "Proposed title with the product-type word replaced (disabled by default; needs team approval)."),
    _t("TYPE_CONFLICT_REVIEW_V1", P, "CONFLICT_REVIEW", ReasonCode.TYPE_CONFLICT.value, N,
       "Review note: the title product type and the image evidence disagree.",
       "Review: the title says product type '{claimed}', but the image evidence suggests '{predicted}'. Please verify the product type."),
    _t("MISSING_COLOR_REVIEW_V1", C, "MISSING_REVIEW", ReasonCode.TEXT_CLAIM_ABSENT.value, N,
       "Review note: the title states no colour (not necessarily an error).",
       "Review: the title does not state a color; the image evidence suggests '{predicted}'. Consider adding the color if appropriate."),
    _t("MISSING_TYPE_REVIEW_V1", P, "MISSING_REVIEW", ReasonCode.TEXT_CLAIM_ABSENT.value, N,
       "Review note: the title states no product type (not necessarily an error).",
       "Review: the title does not state a product type; the image evidence suggests '{predicted}'. Consider adding it if appropriate."),
)


class TemplateRegistry:
    def __init__(self, templates: Iterable[SuggestionTemplate] = DEFAULT_TEMPLATES) -> None:
        self._by_id: dict[str, SuggestionTemplate] = {}
        self._by_key: dict[tuple[AttributeName, str], SuggestionTemplate] = {}
        for t in templates:
            self._validate(t)
            if t.template_id in self._by_id:
                raise TemplateConfigError(f"duplicate template_id {t.template_id}")
            key = (t.attribute, t.purpose)
            if key in self._by_key:
                raise TemplateConfigError(f"duplicate template for {t.attribute.value}/{t.purpose}")
            self._by_id[t.template_id] = t
            self._by_key[key] = t

    @staticmethod
    def _validate(t: SuggestionTemplate) -> None:
        if not isinstance(t.attribute, AttributeName):
            raise TemplateConfigError("unsupported attribute")
        if not _ID.match(t.template_id or ""):
            raise TemplateConfigError(f"bad template_id {t.template_id!r}")
        if not t.version:
            raise TemplateConfigError("template version required")
        if t.purpose not in PURPOSES:
            raise TemplateConfigError(f"bad purpose {t.purpose!r}")
        if not _CODE.match(t.reason_code or ""):
            raise TemplateConfigError(f"bad reason_code {t.reason_code!r}")
        if t.kind == SuggestionKind.REPLACEMENT:
            if t.text or t.purpose != "CONFLICT_REPLACE":
                raise TemplateConfigError("REPLACEMENT templates must be CONFLICT_REPLACE and carry no text")
        elif t.kind == SuggestionKind.REVIEW_NOTE:
            if not t.text.strip() or len(t.text) > 250 or t.purpose == "CONFLICT_REPLACE":
                raise TemplateConfigError("REVIEW_NOTE needs 1..250 chars of text and a *_REVIEW purpose")
            bad = set(_PLACEHOLDER.findall(t.text)) - ALLOWED_PLACEHOLDERS
            if bad:
                raise TemplateConfigError(f"unknown placeholders {sorted(bad)}")
        else:
            raise TemplateConfigError("bad kind")

    def get(self, attribute: AttributeName, purpose: str) -> Optional[SuggestionTemplate]:
        return self._by_key.get((attribute, purpose))

    def by_id(self, template_id: str) -> Optional[SuggestionTemplate]:
        return self._by_id.get(template_id)

    def all(self) -> list[SuggestionTemplate]:
        return sorted(self._by_id.values(), key=lambda t: t.template_id)


def render_note(template: SuggestionTemplate, values: Mapping[str, str]) -> str:
    """Single-pass substitution over TRUSTED template text; inserted values are never re-scanned (no format()/regex on user data)."""
    return _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), template.text)


class DisplayVocabulary:
    """canonical value -> display word per language. The REAL canonical vocabularies belong to Member 2 (tables) and
    Member 1 (aliases); this class only carries them to the engine (D-05/D-06 OPEN)."""

    def __init__(self, mapping: Mapping[tuple[AttributeName, str], Mapping[str, str]]) -> None:
        self._m = {(a, c.strip().lower()): dict(v) for (a, c), v in mapping.items()}

    def display(self, attribute: AttributeName, canonical: str, language: str) -> Optional[str]:
        return self._m.get((attribute, canonical.strip().lower()), {}).get(language)


DEMO_VOCABULARY = DisplayVocabulary({   # SYNTHETIC demo words — NOT the approved vocabulary
    (C, "blue"): {"en": "blue", "ar": "أزرق"}, (C, "red"): {"en": "red", "ar": "أحمر"},
    (C, "black"): {"en": "black", "ar": "أسود"}, (C, "white"): {"en": "white", "ar": "أبيض"},
    (C, "green"): {"en": "green", "ar": "أخضر"},
    (P, "dress"): {"en": "dress", "ar": "فستان"}, (P, "sneakers"): {"en": "sneakers", "ar": "حذاء رياضي"},
    (P, "shirt"): {"en": "shirt", "ar": "قميص"}, (P, "jacket"): {"en": "jacket", "ar": "جاكيت"},
    (P, "t-shirt"): {"en": "t-shirt", "ar": "تيشيرت"},
})


# REAL title corrections use the full set of concrete M2 colour families,
# with unambiguous human-readable words already recognized by M1's parser.
# Do not guess a specific shade (e.g. silver vs grey) from a family prediction.
# multi/unknown deliberately have no replacement. Product-type replacement
# remains disabled by the existing REAL configuration.
REAL_COLOR_WORDS = {
    "black": {"en": "black", "ar": "أسود"},
    "white": {"en": "white", "ar": "أبيض"},
    "grey_silver": {"en": "grey", "ar": "رمادي"},
    "blue": {"en": "blue", "ar": "أزرق"},
    "brown": {"en": "brown", "ar": "بني"},
    "beige_nude": {"en": "beige", "ar": "بيج"},
    "red": {"en": "red", "ar": "أحمر"},
    "pink": {"en": "pink", "ar": "وردي"},
    "purple": {"en": "purple", "ar": "بنفسجي"},
    "green": {"en": "green", "ar": "أخضر"},
    "yellow": {"en": "yellow", "ar": "أصفر"},
    "orange": {"en": "orange", "ar": "برتقالي"},
    "gold": {"en": "gold", "ar": "ذهبي"},
}

REAL_VOCABULARY = DisplayVocabulary({(C, family): words for family, words in REAL_COLOR_WORDS.items()})
