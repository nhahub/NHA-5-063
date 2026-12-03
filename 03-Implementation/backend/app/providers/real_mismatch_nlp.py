
import math

from ..schemas import MismatchReport, MismatchFinding, TextClaims, VisualEvidence
from ..enums import AttributeName, MismatchStatus, Severity, ReasonCode, PredictionState
from ..schemas import ProviderMeta
from ..enums import ProcessingMode


# NEW: Provisional confidence threshold
# Pending final team confirmation
CONFIDENCE_THRESHOLD = 0.70


def make_color_finding(text_color, image_color, color_state, confidence, threshold=CONFIDENCE_THRESHOLD):
    if text_color is None:
        status = MismatchStatus.MISSING
        reason = ReasonCode.TEXT_CLAIM_ABSENT
        severity = Severity.NONE
    elif color_state == PredictionState.UNAVAILABLE:
        status = MismatchStatus.UNDETERMINED
        reason = ReasonCode.PROVIDER_FAILURE
        severity = Severity.UNKNOWN
    elif color_state != PredictionState.PREDICTED or image_color is None:
        status = MismatchStatus.UNDETERMINED
        reason = ReasonCode.IMAGE_PREDICTION_UNKNOWN
        severity = Severity.UNKNOWN

    # UPDATED: Use the shared confidence threshold
    elif confidence is None or confidence < threshold:
        status = MismatchStatus.UNDETERMINED
        reason = ReasonCode.LOW_CONFIDENCE
        severity = Severity.UNKNOWN
    elif text_color == image_color:
        status = MismatchStatus.MATCH
        reason = ReasonCode.COLOR_MATCH
        severity = Severity.NONE
    else:
        status = MismatchStatus.MISMATCH
        reason = ReasonCode.COLOR_CONFLICT
        severity = Severity.MAJOR
    return MismatchFinding(
        name=AttributeName.COLOR, status=status, reason_code=reason.value,
        severity=severity, confidence=confidence, image_value=image_color,
        text_value=text_color
    )


def make_type_finding(text_type, image_type, type_state, confidence, threshold=CONFIDENCE_THRESHOLD):
    if text_type is None:
        status = MismatchStatus.MISSING
        reason = ReasonCode.TEXT_CLAIM_ABSENT
        severity = Severity.NONE
    elif type_state == PredictionState.UNAVAILABLE:
        status = MismatchStatus.UNDETERMINED
        reason = ReasonCode.PROVIDER_FAILURE
        severity = Severity.UNKNOWN
    elif type_state != PredictionState.PREDICTED or image_type is None:
        status = MismatchStatus.UNDETERMINED
        reason = ReasonCode.IMAGE_PREDICTION_UNKNOWN
        severity = Severity.UNKNOWN

    # UPDATED: Use the shared confidence threshold
    elif confidence is None or confidence < threshold:
        status = MismatchStatus.UNDETERMINED
        reason = ReasonCode.LOW_CONFIDENCE
        severity = Severity.UNKNOWN
    elif text_type == image_type:
        status = MismatchStatus.MATCH
        reason = ReasonCode.TYPE_MATCH
        severity = Severity.NONE
    else:
        status = MismatchStatus.MISMATCH
        reason = ReasonCode.TYPE_CONFLICT
        severity = Severity.MAJOR
    return MismatchFinding(
        name=AttributeName.PRODUCT_TYPE, status=status, reason_code=reason.value,
        severity=severity, confidence=confidence, image_value=image_type,
        text_value=text_type
    )


def make_mismatch_report(text: TextClaims, visual: VisualEvidence, type_threshold=CONFIDENCE_THRESHOLD, color_threshold=CONFIDENCE_THRESHOLD):

    if text.listing_id != visual.listing_id:
        raise ValueError("Listing IDs must match")

    type_finding = make_type_finding(
        text.claimed_type,
        visual.predicted_type,
        visual.type_state,
        visual.type_confidence, type_threshold
    )

    color_finding = make_color_finding(
        text.claimed_color,
        visual.predicted_color,
        visual.color_state,
        visual.color_confidence, color_threshold
    )

    # # Debugging
    # print("Type finding name:", type_finding.name)
    # print("Color finding name:", color_finding.name)
    # print("Are names equal?", type_finding.name == color_finding.name)

    return MismatchReport(
        listing_id=text.listing_id,
        attributes=[type_finding, color_finding],
        rule_version="1.0.0-draft"
    )


class RealMismatchProvider:

    meta = ProviderMeta(
        provider_name="real_mismatch",
        mode=ProcessingMode.REAL,
        is_stub=False
    )

    def __init__(self, type_threshold=CONFIDENCE_THRESHOLD, color_threshold=CONFIDENCE_THRESHOLD):
        if any(not math.isfinite(x) or not 0 <= x <= 1 for x in (type_threshold, color_threshold)):
            raise ValueError("Invalid comparison confidence threshold")
        self.type_threshold, self.color_threshold = type_threshold, color_threshold

    def compare(
        self,
        visual_evidence: VisualEvidence,
        text_claims: TextClaims
    ) -> MismatchReport:

        # UPDATED: Store the mismatch report in a variable
        result = make_mismatch_report(
            text_claims,
            visual_evidence, self.type_threshold, self.color_threshold
        )

        # NEW: Include provider metadata in MismatchReport
        return result.model_copy(
            update={"provider_meta": self.meta}
        )


# NEW NOTES:

# CONFIDENCE_THRESHOLD --> Minimum confidence required
# to compare the image prediction with the text claim.

# Using one constant prevents inconsistent thresholds
# between product type and color.

# Provider Metadata --> identifies the provider
# responsible for generating the mismatch report.

# model_copy() --> creates a copy of the Pydantic model
# while updating the specified fields.

# Threshold and severity rules are provisional
# until confirmed by the team.



