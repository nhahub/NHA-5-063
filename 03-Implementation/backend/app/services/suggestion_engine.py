"""SuggestedFixEngine (Day 4) — deterministic, controlled, explainable.

Proposes POSSIBLE corrections from validated evidence; it never decides queue state (ReviewPolicy owns that), never edits
or publishes anything, never calls an LLM. Every suggestion is PROPOSED and traceable via reason_code + template_id.
Neither modality is assumed to be ground truth: the engine only proposes, a human decides.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Optional

from ..config import SuggestionConfig
from ..enums import (AttributeName, LanguageTag, MismatchStatus as S, PredictionState, SkipCode, SourceField,
                     SuggestionKind, SuggestionStatus)
from ..schemas import (ListingInput, MismatchFinding, MismatchReport, SourceSpan, SuggestedFix, TextClaims,
                       VisualEvidence)
from .suggestion_templates import DEMO_VOCABULARY, DisplayVocabulary, SuggestionTemplate, TemplateRegistry, render_note

ENGINE_VERSION = "1"


class SuggestionInputError(ValueError):
    """Inputs are inconsistent (e.g. different listing_id). The orchestrator reports it as a non-fatal issue."""


@dataclass(frozen=True)
class Skipped:
    field: str
    code: SkipCode
    detail: str


@dataclass
class SuggestionResult:
    fixes: list[SuggestedFix] = field(default_factory=list)
    skipped: list[Skipped] = field(default_factory=list)


def verify_span(title: str, span: SourceSpan) -> Optional[str]:
    """Returns None if the span is safe to edit, else a short reason. Offsets are indexes into the ORIGINAL seller_title
    as a Python str (Unicode code points; NOT normalised, NOT UTF-16/bytes). The substring must equal span.text exactly."""
    if span.source_field != SourceField.TITLE:
        return "span is not about the title"
    if not (isinstance(span.start, int) and isinstance(span.end, int)) or not (0 <= span.start < span.end <= len(title)):
        return "span offsets out of range for the title"
    if title[span.start:span.end] != span.text:
        return "span text does not match the title at those offsets (stale or normalised offsets)"
    return None


def _match_case(sample: str, word: str) -> str:
    if len(sample) > 1 and sample.isupper():
        return word.upper()
    if sample[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


def _lang(tag: LanguageTag) -> Optional[str]:
    return tag.value if tag in (LanguageTag.EN, LanguageTag.AR) else None   # mixed/unknown -> no safe replacement language


class SuggestedFixEngine:
    def __init__(self, config: SuggestionConfig | None = None, registry: TemplateRegistry | None = None,
                 vocabulary: DisplayVocabulary | None = None) -> None:
        self.config = config or SuggestionConfig()
        self.registry = registry or TemplateRegistry()
        self.vocabulary = vocabulary or DEMO_VOCABULARY
        for a in AttributeName:                              # fail fast on an incomplete registry
            for purpose in ("CONFLICT_REVIEW", "MISSING_REVIEW"):
                if self.registry.get(a, purpose) is None:
                    from .suggestion_templates import TemplateConfigError
                    raise TemplateConfigError(f"missing template {a.value}/{purpose}")

    # ---------------------------------------------------------------------------------------------
    def generate(self, listing: ListingInput, visual_evidence: Optional[VisualEvidence],
                 text_claims: Optional[TextClaims], mismatch_report: MismatchReport) -> SuggestionResult:
        res = SuggestionResult()
        if not self.config.enabled:
            res.skipped.append(Skipped("*", SkipCode.SUGGESTIONS_DISABLED, "suggestion generation is disabled"))
            return res
        ids = {listing.listing_id, mismatch_report.listing_id}
        ids |= {x.listing_id for x in (visual_evidence, text_claims) if x is not None}
        if len(ids) != 1:
            raise SuggestionInputError("listing_id differs between listing, evidence and report")
        # A single-field title replacement must not leave a known conflict in another field.
        type_findings = [f for f in mismatch_report.attributes if f.name == AttributeName.PRODUCT_TYPE]
        color_findings = [f for f in mismatch_report.attributes if f.name == AttributeName.COLOR]
        category_conflict = bool(visual_evidence and set(visual_evidence.image_flags) & {
            "SELLER_CATEGORY_CONFLICT", "SELLER_CATEGORY_UNRESOLVED", "UNSUPPORTED_CATEGORY", "CLIP_SCOPE_DISAGREEMENT"})
        block_replacement = {
            AttributeName.COLOR: category_conflict or not any(f.status == S.MATCH for f in type_findings),
            AttributeName.PRODUCT_TYPE: category_conflict or not any(f.status == S.MATCH for f in color_findings),
        }
        seen: set[str] = set()
        for f in sorted(mismatch_report.attributes, key=lambda x: str(getattr(x.name, "value", x.name))):
            fix = self._one(listing, visual_evidence, text_claims, f, res.skipped, block_replacement.get(f.name, True))
            if fix is not None and fix.suggestion_id not in seen:          # duplicate prevention
                seen.add(fix.suggestion_id)
                res.fixes.append(fix)
        return res

    # ---------------------------------------------------------------------------------------------
    def _one(self, listing, visual, text, f: MismatchFinding, skipped: list[Skipped], block_replacement: bool = False) -> Optional[SuggestedFix]:
        name = f.name
        if not isinstance(name, AttributeName):                    # e.g. a rogue provider payload
            skipped.append(Skipped(str(name), SkipCode.UNSUPPORTED_ATTRIBUTE, "attribute is not supported by the MVP"))
            return None
        fld = name.value
        if f.status == S.MATCH:
            return None
        if f.status == S.UNDETERMINED:
            skipped.append(Skipped(fld, SkipCode.FINDING_NOT_ACTIONABLE, f"finding undetermined ({f.reason_code})"))
            return None
        if f.status == S.MISSING:
            skipped.append(Skipped(fld, SkipCode.MISSING_CLAIM_OBSERVED,
                                   "the title states no value for this attribute (not treated as an error)"
                                   + ("" if self.config.suggest_missing_attribute else "; missing-attribute suggestions are disabled (business rule OPEN)")))
            if not self.config.suggest_missing_attribute:
                return None
        # evidence eligibility (MISMATCH, or MISSING when enabled)
        pred, claimed, why = self._evidence(name, visual, text, f)
        if why is not None:
            skipped.append(Skipped(fld, why[0], why[1]))
            return None
        title = listing.seller_title
        if f.status == S.MISSING:
            return self._note(listing, name, "MISSING_REVIEW", claimed, pred)
        # MISMATCH: try a replacement, else fall back to a review note (never a silent edit)
        replace_ok = name == AttributeName.COLOR or self.config.allow_type_replacement
        if not replace_ok:
            skipped.append(Skipped(fld, SkipCode.REPLACEMENT_POLICY_DISABLED,
                                   "title replacement for this attribute is disabled by default; review note proposed"))
            return self._note(listing, name, "CONFLICT_REVIEW", claimed, pred)
        if block_replacement:
            skipped.append(Skipped(fld, SkipCode.REPLACEMENT_POLICY_DISABLED,
                                   "Cross-attribute guard: another attribute is unresolved or category conflicts; manual review only"))
            return self._note(listing, name, "CONFLICT_REVIEW", claimed, pred)
        fix, fb = self._replacement(listing, text, name, claimed, pred)
        if fix is not None:
            return fix
        skipped.append(Skipped(fld, fb[0], fb[1] + "; review note proposed instead"))
        return self._note(listing, name, "CONFLICT_REVIEW", claimed, pred)

    def _evidence(self, name, visual, text, f):
        """-> (predicted, claimed, None) when eligible, else (None, None, (SkipCode, detail))."""
        cfg = self.config
        if visual is None:
            return None, None, (SkipCode.CV_EVIDENCE_UNAVAILABLE, "no visual evidence (CV unavailable); nothing image-based is proposed")
        if text is None:
            return None, None, (SkipCode.NLP_EVIDENCE_UNAVAILABLE, "no text claims available")
        is_color = name == AttributeName.COLOR
        state = visual.color_state if is_color else visual.type_state
        pred = visual.predicted_color if is_color else visual.predicted_type
        conf = visual.color_confidence if is_color else visual.type_confidence
        claimed = text.claimed_color if is_color else text.claimed_type
        if state != PredictionState.PREDICTED or pred is None:
            return None, None, (SkipCode.CV_EVIDENCE_UNAVAILABLE, f"image evidence is {getattr(state, 'value', state)} for this attribute")
        if f.status == S.MISMATCH:
            if claimed is None:
                return None, None, (SkipCode.EVIDENCE_INCONSISTENT, "finding says MISMATCH but TextClaims has no claim")
            if (f.image_value or "").strip().lower() != pred.strip().lower() or (f.text_value or "").strip().lower() != claimed.strip().lower():
                return None, None, (SkipCode.EVIDENCE_INCONSISTENT, "finding values differ from VisualEvidence/TextClaims (stale evidence)")
        elif claimed is not None:
            return None, None, (SkipCode.EVIDENCE_INCONSISTENT, "finding says MISSING but TextClaims has a claim")
        if conf is None:
            return None, None, (SkipCode.CONFIDENCE_UNAVAILABLE, "no confidence value; specific corrections need one")
        low_flag = "LOW_CONFIDENCE_COLOR" if is_color else "LOW_CONFIDENCE_TYPE"
        if conf < cfg.min_confidence or low_flag in visual.image_flags:
            return None, None, (SkipCode.LOW_CONFIDENCE, f"confidence below the PROVISIONAL threshold {cfg.min_confidence} or flagged low-confidence")
        if set(visual.image_flags) & cfg.blocking_image_flags:
            return None, None, (SkipCode.IMAGE_QUALITY_BLOCKS, "image-quality flags make a specific correction unreliable")
        return pred, claimed, None

    # ---------------------------------------------------------------------------------------------
    def _replacement(self, listing, text, name, claimed, pred):
        tmpl = self.registry.get(name, "CONFLICT_REPLACE")
        if tmpl is None:
            return None, (SkipCode.REPLACEMENT_POLICY_DISABLED, "no replacement template registered")
        spans = {(s.start, s.end, s.text): s for s in text.source_spans if s.attribute == name}
        if not spans:
            return None, (SkipCode.NO_SOURCE_SPAN, "NLP provided no source span")
        if len(spans) > 1:
            return None, (SkipCode.AMBIGUOUS_SOURCE_SPANS, "several occurrences of this attribute; not replacing blindly")
        span = next(iter(spans.values()))
        bad = verify_span(listing.seller_title, span)
        if bad:
            return None, (SkipCode.UNSAFE_SOURCE_SPAN, bad)
        lang = _lang(text.language_tag)
        word = self.vocabulary.display(name, pred, lang) if lang else None
        if word is None:
            return None, (SkipCode.NO_DISPLAY_VOCABULARY, "no approved display word for the predicted value in the title language")
        new = listing.seller_title[:span.start] + _match_case(span.text, word) + listing.seller_title[span.end:]
        if not new.strip() or new == listing.seller_title or len(new) > self.config.max_title_len or any(ord(c) < 32 for c in new):
            return None, (SkipCode.PROPOSED_TEXT_INVALID, "proposed title would be empty, unchanged, too long or contain control characters")
        return self._build(listing, name, tmpl, claimed, pred, new), None

    def _note(self, listing, name, purpose, claimed, pred) -> SuggestedFix:
        tmpl = self.registry.get(name, purpose)
        text = render_note(tmpl, {"claimed": claimed or "", "predicted": pred})
        return self._build(listing, name, tmpl, claimed, pred, text)

    def _build(self, listing, name, tmpl: SuggestionTemplate, claimed, pred, proposed: str) -> SuggestedFix:
        canon = json.dumps({"engine": ENGINE_VERSION, "template": tmpl.template_id, "listing": listing.listing_id,
                            "field": name.value, "claimed": (claimed or "").strip().lower(), "predicted": pred.strip().lower(),
                            "title_sha256": hashlib.sha256(listing.seller_title.encode("utf-8")).hexdigest()},
                           sort_keys=True, ensure_ascii=True)
        sid = "SUG-" + hashlib.sha256(canon.encode("ascii")).hexdigest()[:20]     # content-derived; text is hashed, never exposed
        fix = SuggestedFix(suggestion_id=sid, listing_id=listing.listing_id, field=name, original_text=listing.seller_title,
                           proposed_text=proposed, reason_code=tmpl.reason_code, template_id=tmpl.template_id,
                           status=SuggestionStatus.PROPOSED)
        return SuggestedFix.model_validate(fix.model_dump())                      # re-validated before leaving the engine


@dataclass(frozen=True)
class SuggestionView:
    suggestion_id: str
    field: str
    kind: str                 # REPLACEMENT | REVIEW_NOTE | UNKNOWN (legacy/unknown template)
    template_id: str
    template_version: Optional[str]
    reason_code: str
    status: str
    requires_seller_decision: bool
    explanation: str


def describe_suggestion(fix: SuggestedFix, registry: TemplateRegistry | None = None) -> SuggestionView:
    """Derives UI/QA metadata from the stored SuggestedFix + template registry (nothing extra needs persisting)."""
    t = (registry or TemplateRegistry()).by_id(fix.template_id)
    return SuggestionView(fix.suggestion_id, fix.field.value, t.kind.value if t else "UNKNOWN", fix.template_id,
                          t.version if t else None, fix.reason_code, fix.status.value, True,
                          t.description if t else "Suggestion from an unregistered template; treat as a review note.")
