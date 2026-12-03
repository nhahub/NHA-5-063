from app.schemas import ListingInput, VisualEvidence
from app.providers.real_nlp import RealNLPProvider
from app.providers.real_mismatch_nlp import RealMismatchProvider
from app.providers.interfaces import NLPProvider, MismatchProvider
from app.providers.conformance import check_nlp_provider, check_mismatch_provider

# Create real providers

nlp = RealNLPProvider()
mismatch = RealMismatchProvider()


# Check provider interfaces

assert isinstance(nlp, NLPProvider)
assert isinstance(mismatch, MismatchProvider)

print("PASS: Provider Interfaces")


# Create test listings

titles = [
    "Beautiful Red Dress",
    "Blue Shirt",
    "فستان أحمر",
    "قميص أزرق",
    "Unknown Product",
    "Black Jacket",
    "فستان Red"
]

listings = []

for i, title in enumerate(titles, start=1):

    listing = ListingInput(
        listing_id=f"L{i:03}",
        product_id=f"P{i:03}",
        image_path_or_upload_ref="images/test.jpg",
        seller_title=title
    )

    listings.append(listing)


# NLP Provider Conformance Test

nlp_violations = check_nlp_provider(
    nlp,
    listings,
    expect_real=True,
    deterministic=True
)

assert nlp_violations == [], nlp_violations

print("PASS: NLP Provider Conformance")


# Create mock visual evidence and real text claims

pairs = []

for listing in listings:

    text_claims = nlp.extract(listing)

    visual_evidence = VisualEvidence(
        listing_id=listing.listing_id,
        predicted_type="dress",
        predicted_color="blue",
        type_confidence=0.95,
        color_confidence=0.90,
        model_version="mock-test"
    )

    pairs.append((visual_evidence, text_claims))


# Mismatch Provider Conformance Test

mismatch_violations = check_mismatch_provider(
    mismatch,
    pairs,
    expect_real=True
)

assert mismatch_violations == [], mismatch_violations

print("PASS: Mismatch Provider Conformance")


print("\n--- ALL CONFORMANCE TESTS PASSED ---")
