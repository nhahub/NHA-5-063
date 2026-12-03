"""NLP + mismatch adapter TEMPLATES for Member 1. They conform to the contract but extract NOTHING (no claims;
all findings UNDETERMINED) until you implement your lexicon/rules. They never invent claims.
Register: create_app(nlp=MyNLPAdapter(), mismatch=MyMismatchAdapter())
Check:    python scripts/check_provider.py nlp examples.adapters.nlp_adapter_example:MyNLPAdapter
          python scripts/check_provider.py mismatch examples.adapters.nlp_adapter_example:MyMismatchAdapter
"""
from app.enums import AttributeName, LanguageTag, MismatchStatus, ProcessingMode, Severity
from app.schemas import (ListingInput, MismatchFinding, MismatchReport, ProviderMeta, TextClaims, VisualEvidence)


class MyNLPAdapter:
    meta = ProviderMeta(provider_name="my_nlp", mode=ProcessingMode.REAL, is_stub=False, note="template adapter")

    def extract(self, listing_input: ListingInput) -> TextClaims:
        title = listing_input.seller_title          # (description exists but the MVP does not use it)
        # TODO(M1): normalise, match EN/AR lexicons, return claimed_type/claimed_color + SourceSpan(start,end) into `title`
        return TextClaims(listing_id=listing_input.listing_id, language_tag=LanguageTag.UNKNOWN,
                          extraction_flags=["NOT_IMPLEMENTED"], provider_meta=self.meta)


class MyMismatchAdapter:
    meta = ProviderMeta(provider_name="my_mismatch", mode=ProcessingMode.REAL, is_stub=False, note="template adapter")
    RULE_VERSION = "rules-template-0"

    def compare(self, visual_evidence: VisualEvidence, text_claims: TextClaims) -> MismatchReport:
        # TODO(M1): deterministic rules. Reminder: no claim => MISSING (never MATCH); unknown/low-confidence image => UNDETERMINED.
        return MismatchReport(
            listing_id=visual_evidence.listing_id, rule_version=self.RULE_VERSION, provider_meta=self.meta,
            attributes=[MismatchFinding(name=n, status=MismatchStatus.UNDETERMINED, reason_code="NOT_IMPLEMENTED",
                                        severity=Severity.UNKNOWN) for n in AttributeName])
