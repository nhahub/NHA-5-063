from app.schemas import ListingInput, MismatchFinding, SourceSpan, MismatchReport, TextClaims, VisualEvidence
from app.enums import AttributeName, MismatchStatus, Severity, ReasonCode, PredictionState, SourceField
from pydantic import ValidationError
from app.lexicons.colors import colors_lexicon
from app.providers.real_nlp import normalize_with_mapping, find_in_lexicon, find_match_in_lexicon
from app.providers.real_nlp import extract_simple
from app.providers.real_nlp import normalize_text
from app.providers.real_mismatch_nlp import make_color_finding, make_type_finding, make_mismatch_report
from app.providers.real_nlp import RealNLPProvider
from app.providers.real_mismatch_nlp import RealMismatchProvider
from app.enums import LanguageTag, ProcessingMode

# Check that the functions are imported from the real mismatch provider

assert make_color_finding.__module__ == "app.providers.real_mismatch_nlp"
assert make_type_finding.__module__ == "app.providers.real_mismatch_nlp"
assert make_mismatch_report.__module__ == "app.providers.real_mismatch_nlp"

print("PASS: Mismatch Provider Imported Successfully")


titles = [
    "Beautiful Blue Shirt",
    "Red Dress for Women",
    "قميص أزرق",
    "فستان أحمر",
    "Black Jacket",
    "تيشيرت بينك",
    "فُسْتَان أَحْمَر",
    "  قَمِيص     أَزْرَق  ",
    "   BEAUTIFUL    BLUE    SHIRT   ",

    # Edge Cases
    #"",
    "Beautiful Purple Shirt",
    "Red and Blue Dress",
    "Unknown Product",
    "فستان Red",
    "RED   SHIRT",
    "BLUE",
    "BLACK JACKET",
    "Nice summer dress",
    "Beautiful item",
    "red blue shirt",
    "shirtless",
    "   BLUE   SHIRT   "
]

for i, title in enumerate(titles, start=1): #enumerate--->takes each element in the list one by one and gives each one a number
    listing = ListingInput(
        listing_id=f"L{i:03}",
        product_id=f"P{i:03}",
        image_path_or_upload_ref="images/test.jpg",
        seller_title=title
    )

    result = extract_simple(listing)

    print(f"\nTitle: {title}")
    print(f"Type: {result.claimed_type}")
    print(f"Color: {result.claimed_color}")
    print(f"Language: {result.language_tag.value}")
    for span in result.source_spans:
        print("Span:", span)
        print("Correct position:", listing.seller_title[span.start:span.end] == span.text)
    print("Before ListingInput:", repr(title))
    print("After ListingInput:", repr(listing.seller_title))


print(normalize_text("BLUE SHIRT"))
print(normalize_text("Red Dress"))
print(normalize_text("قميص أزرق"))
print(normalize_text("BLACK Jacket"))
print(normalize_text("فستان أَحْمَر"))

print("\n--- Normalization Tests ---")
for title in ["RED   SHIRT", "فُسْتَان أَحْمَر"]:
    normalized, positions = normalize_with_mapping(title)
    print("Original:", title)
    print("Normalized:", normalized)
    print("Old normalization:", normalize_text(title))
    print("Positions:", positions)
    assert normalized == normalize_text(title)

print("\n--- Empty Title Validation Test ---")
try:
    ListingInput(listing_id="L999", product_id="P999",
                 image_path_or_upload_ref="images/test.jpg", seller_title="")
except ValidationError:
    print("Pass: Empty title was rejected")
else:
    raise AssertionError("Empty title was accepted")


print("\n--- Color Mismatch Tests ---")
tests = [
    ("red", "red", PredictionState.PREDICTED, 0.95),
    ("red", "blue", PredictionState.PREDICTED, 0.95),
    (None, "blue", PredictionState.PREDICTED, 0.95),
    ("red", None, PredictionState.UNKNOWN, None),
    ("red", "blue", PredictionState.PREDICTED, 0.30),
    ("red", None, PredictionState.UNAVAILABLE, None),
]
for args in tests:
    result = make_color_finding(*args)
    print(result.status.value, "-", result.reason_code)

print("\n--- Product Type Mismatch Test ---")
result = make_type_finding("dress", "shirt", PredictionState.PREDICTED, 0.95)
print(result.status.value)
print(result.reason_code)



print("\n--- Mismatch Report Test ---")

listing = ListingInput(
    listing_id="L100",
    product_id="P100",
    image_path_or_upload_ref="images/test.jpg",
    seller_title="Beautiful Red Dress"
)

text = extract_simple(listing)

visual = VisualEvidence(
    listing_id="L100",
    predicted_type="dress",
    predicted_color="blue",
    type_state=PredictionState.PREDICTED,
    color_state=PredictionState.PREDICTED,
    type_confidence=0.95,
    color_confidence=0.90,
    model_version="mock-test"
)

report = make_mismatch_report(text, visual)

print("Listing ID:", report.listing_id)
print("Rule Version:", report.rule_version)

for finding in report.attributes:
    print("Attribute:", finding.name.value)
    print("Status:", finding.status.value)
    print("Reason:", finding.reason_code)
    print("Severity:", finding.severity.value)
    print("--------------------")


print("\n--- Mismatch Report Assertions ---")

assert report.listing_id == "L100"

assert len(report.attributes) == 2

assert report.attributes[0].name == AttributeName.PRODUCT_TYPE
assert report.attributes[0].status == MismatchStatus.MATCH
assert report.attributes[0].reason_code == ReasonCode.TYPE_MATCH.value
assert report.attributes[0].severity == Severity.NONE

assert report.attributes[1].name == AttributeName.COLOR
assert report.attributes[1].status == MismatchStatus.MISMATCH
assert report.attributes[1].reason_code == ReasonCode.COLOR_CONFLICT.value
assert report.attributes[1].severity == Severity.MAJOR

print("PASS: Mismatch Report Test")


# Automated Color Tests

print("\n--- Automated Color Tests ---")

color_tests = [
    # Match
    ("red", "red", PredictionState.PREDICTED, 0.95,
     MismatchStatus.MATCH, ReasonCode.COLOR_MATCH, Severity.NONE),

    # Mismatch
    ("red", "blue", PredictionState.PREDICTED, 0.95,
     MismatchStatus.MISMATCH, ReasonCode.COLOR_CONFLICT, Severity.MAJOR),

    # Missing text claim
    (None, "blue", PredictionState.PREDICTED, 0.95,
     MismatchStatus.MISSING, ReasonCode.TEXT_CLAIM_ABSENT, Severity.NONE),

    # Unknown image prediction
    ("red", None, PredictionState.UNKNOWN, None,
     MismatchStatus.UNDETERMINED, ReasonCode.IMAGE_PREDICTION_UNKNOWN, Severity.UNKNOWN),

    # Low confidence
    ("red", "blue", PredictionState.PREDICTED, 0.30,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN),

    # Provider unavailable
    ("red", None, PredictionState.UNAVAILABLE, None,
     MismatchStatus.UNDETERMINED, ReasonCode.PROVIDER_FAILURE, Severity.UNKNOWN),

    # Confidence exactly at threshold
    ("red", "blue", PredictionState.PREDICTED, 0.70,
     MismatchStatus.MISMATCH, ReasonCode.COLOR_CONFLICT, Severity.MAJOR),

    # Confidence below threshold
    ("red", "blue", PredictionState.PREDICTED, 0.69,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN),

    # Missing confidence
    ("red", "blue", PredictionState.PREDICTED, None,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN),

    # Same color but low confidence
    ("red", "red", PredictionState.PREDICTED, 0.30,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN)
]

for i, test in enumerate(color_tests, start=1):

    # Tuple Unpacking
    text_color, image_color, state, confidence, expected_status, expected_reason, expected_severity = test

    result = make_color_finding(
        text_color,
        image_color,
        state,
        confidence
    )

    assert result.name == AttributeName.COLOR
    assert result.status == expected_status
    assert result.reason_code == expected_reason.value
    assert result.severity == expected_severity
    assert result.text_value == text_color
    assert result.image_value == image_color
    assert result.confidence == confidence

    print(f"PASS: Color Test {i}")

print("PASS: All 10 Color Tests")


# Automated Product Type Tests

print("\n--- Automated Product Type Tests ---")

type_tests = [
    # Match
    ("dress", "dress", PredictionState.PREDICTED, 0.95,
     MismatchStatus.MATCH, ReasonCode.TYPE_MATCH, Severity.NONE),

    # Mismatch
    ("dress", "shirt", PredictionState.PREDICTED, 0.95,
     MismatchStatus.MISMATCH, ReasonCode.TYPE_CONFLICT, Severity.MAJOR),

    # Missing text claim
    (None, "shirt", PredictionState.PREDICTED, 0.95,
     MismatchStatus.MISSING, ReasonCode.TEXT_CLAIM_ABSENT, Severity.NONE),

    # Unknown image prediction
    ("dress", None, PredictionState.UNKNOWN, None,
     MismatchStatus.UNDETERMINED, ReasonCode.IMAGE_PREDICTION_UNKNOWN, Severity.UNKNOWN),

    # Low confidence
    ("dress", "shirt", PredictionState.PREDICTED, 0.30,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN),

    # Provider unavailable
    ("dress", None, PredictionState.UNAVAILABLE, None,
     MismatchStatus.UNDETERMINED, ReasonCode.PROVIDER_FAILURE, Severity.UNKNOWN),

    # Confidence exactly at threshold
    ("dress", "shirt", PredictionState.PREDICTED, 0.70,
     MismatchStatus.MISMATCH, ReasonCode.TYPE_CONFLICT, Severity.MAJOR),

    # Confidence below threshold
    ("dress", "shirt", PredictionState.PREDICTED, 0.69,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN),

    # Missing confidence
    ("dress", "shirt", PredictionState.PREDICTED, None,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN),

    # Same product type but low confidence
    ("dress", "dress", PredictionState.PREDICTED, 0.30,
     MismatchStatus.UNDETERMINED, ReasonCode.LOW_CONFIDENCE, Severity.UNKNOWN)
]

for i, test in enumerate(type_tests, start=1):

    text_type, image_type, state, confidence, expected_status, expected_reason, expected_severity = test

    result = make_type_finding(
        text_type,
        image_type,
        state,
        confidence
    )

    assert result.name == AttributeName.PRODUCT_TYPE
    assert result.status == expected_status
    assert result.reason_code == expected_reason.value
    assert result.severity == expected_severity
    assert result.text_value == text_type
    assert result.image_value == image_type
    assert result.confidence == confidence

    print(f"PASS: Product Type Test {i}")

print("PASS: All 10 Product Type Tests")


# Listing ID Validation Test

print("\n--- Listing ID Validation Test ---")

wrong_visual = VisualEvidence(
    listing_id="L200",
    predicted_type="dress",
    predicted_color="blue",
    type_state=PredictionState.PREDICTED,
    color_state=PredictionState.PREDICTED,
    type_confidence=0.95,
    color_confidence=0.90,
    model_version="mock-test"
)

try:
    make_mismatch_report(text, wrong_visual)

except ValueError as error:
    assert str(error) == "Listing IDs must match"
    print("PASS: Different listing IDs were rejected")

else:
    raise AssertionError("Different listing IDs were accepted")


# Automated NLP and Source Span Tests

print("\n--- Automated NLP and Source Span Tests ---")

nlp_tests = [
    ("Beautiful Blue Shirt", "shirt", "blue"),
    ("Red Dress for Women", "dress", "red"),
    ("قميص أزرق", "shirt", "blue"),
    ("فستان أحمر", "dress", "red"),
    ("Black Jacket", "jacket", "black"),
    ("تيشيرت بينك", "tshirt", "pink"),
    ("فُسْتَان أَحْمَر", "dress", "red"),
    ("  قَمِيص     أَزْرَق  ", "shirt", "blue"),
    ("   BEAUTIFUL    BLUE    SHIRT   ", "shirt", "blue"),
    ("Beautiful Purple Shirt", "shirt", "purple"),
    ("Unknown Product", None, None),
    ("فستان Red", "dress", "red"),
    ("RED   SHIRT", "shirt", "red"),
    ("BLUE", None, "blue"),
    ("Nice summer dress", "dress", None),
    ("Beautiful item", None, None),
    ("shirtless", None, None)
]

for i, test in enumerate(nlp_tests, start=1):

    title, expected_type, expected_color = test

    listing = ListingInput(
        listing_id=f"NLP{i:03}",
        product_id=f"P{i:03}",
        image_path_or_upload_ref="images/test.jpg",
        seller_title=title
    )

    result = extract_simple(listing)

    assert result.listing_id == listing.listing_id
    assert result.claimed_type == expected_type
    assert result.claimed_color == expected_color

    # Expected attributes based on extracted claims
    expected_attributes = set()

    if expected_type is not None:
        expected_attributes.add(AttributeName.PRODUCT_TYPE)

    if expected_color is not None:
        expected_attributes.add(AttributeName.COLOR)

    actual_attributes = set()

    for span in result.source_spans:

        # Check source field
        assert span.source_field == SourceField.TITLE

        # Check valid start and end positions
        assert 0 <= span.start < span.end <= len(listing.seller_title)

        # Check that span text matches the original title
        assert listing.seller_title[span.start:span.end] == span.text

        actual_attributes.add(span.attribute)

    # Check that each extracted claim has exactly one span
    assert actual_attributes == expected_attributes
    assert len(result.source_spans) == len(expected_attributes)

    print(f"PASS: NLP and Source Span Test {i}")

print("PASS: All 17 NLP and Source Span Tests")


print("\n--- ALL AUTOMATED TESTS PASSED ---")


# NEW: Tests for NLP improvements and Provider Metadata


print("\n--- Advanced NLP Tests ---")

advanced_tests = [
    # Mixed language
    ("فستان Red", "dress", "red", LanguageTag.MIXED,
     ["فستان"], ["Red"]),

    # Repeated color
    ("Red Red Dress", "dress", "red", LanguageTag.EN,
     ["Dress"], ["Red", "Red"]),

    # Longer color phrase
    ("Baby Blue Dress", "dress", "blue", LanguageTag.EN,
     ["Dress"], ["Baby Blue"]),

    # Overlapping product type
    ("White T-shirt", "tshirt", "white", LanguageTag.EN,
     ["T-shirt"], ["White"]),

    # Unknown language
    ("12345", None, None, LanguageTag.UNKNOWN,
     [], []),

    # Repeated product type
    ("Dress Dress", "dress", None, LanguageTag.EN,
     ["Dress", "Dress"], []),

    # Repeated Arabic color
    ("فستان أحمر أحمر", "dress", "red", LanguageTag.AR,
     ["فستان"], ["أحمر", "أحمر"]),

    # Unicode source spans
    ("Café 👗 Red Dress", "dress", "red", LanguageTag.EN,
     ["Dress"], ["Red"]),

    # Multiple different colors
    # Day 6: conflicting families have no certain color claim.
    ("Blue Red Dress", "dress", None, LanguageTag.EN,
     ["Dress"], []),

    # Repeated color with different synonyms
    ("Navy Blue Dress", "dress", "blue", LanguageTag.EN,
     ["Dress"], ["Navy Blue"])
]


for i, test in enumerate(advanced_tests, start=1):

    (
        title,
        expected_type,
        expected_color,
        expected_language,
        expected_type_spans,
        expected_color_spans
    ) = test

    listing = ListingInput(
        listing_id=f"ADV{i:03}",
        product_id=f"P{i:03}",
        image_path_or_upload_ref="images/test.jpg",
        seller_title=title
    )

    result = extract_simple(listing)

    assert result.claimed_type == expected_type
    assert result.claimed_color == expected_color
    assert result.language_tag == expected_language

    actual_type_spans = [
        span.text for span in result.source_spans
        if span.attribute == AttributeName.PRODUCT_TYPE
    ]

    actual_color_spans = [
        span.text for span in result.source_spans
        if span.attribute == AttributeName.COLOR
    ]

    assert actual_type_spans == expected_type_spans
    assert actual_color_spans == expected_color_spans

    for span in result.source_spans:

        assert span.source_field == SourceField.TITLE

        assert 0 <= span.start < span.end <= len(
            listing.seller_title
        )

        assert listing.seller_title[
            span.start:span.end
        ] == span.text

    print(f"PASS: Advanced NLP Test {i}")


print("PASS: All 10 Advanced NLP Tests")


# Provider Metadata Tests

print("\n--- Provider Metadata Tests ---")

nlp_provider = RealNLPProvider()
mismatch_provider = RealMismatchProvider()

listing = ListingInput(
    listing_id="META001",
    product_id="P001",
    image_path_or_upload_ref="images/test.jpg",
    seller_title="Red Dress"
)

text = nlp_provider.extract(listing)

assert text.provider_meta is not None
assert text.provider_meta.provider_name == "real_nlp"
assert text.provider_meta.mode == ProcessingMode.REAL
assert text.provider_meta.is_stub is False

print("PASS: NLP Provider Metadata")


visual = VisualEvidence(
    listing_id="META001",
    predicted_type="dress",
    predicted_color="blue",
    type_state=PredictionState.PREDICTED,
    color_state=PredictionState.PREDICTED,
    type_confidence=0.95,
    color_confidence=0.90,
    model_version="mock-test"
)

report = mismatch_provider.compare(visual, text)

assert report.provider_meta is not None
assert report.provider_meta.provider_name == "real_mismatch"
assert report.provider_meta.mode == ProcessingMode.REAL
assert report.provider_meta.is_stub is False

print("PASS: Mismatch Provider Metadata")

print("\n--- ALL ADVANCED TESTS PASSED ---")

