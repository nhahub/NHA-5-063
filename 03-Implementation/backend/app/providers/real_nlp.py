
import re
from ..schemas import ListingInput, TextClaims, SourceSpan
from ..enums import LanguageTag, AttributeName, SourceField
from ..lexicons.clothes import clothes_lexicon
from ..lexicons.colors import colors_lexicon
from ..schemas import ProviderMeta
from ..enums import ProcessingMode

product_types = ["dress", "shirt", "pants", "shoes", "bag"]
colors = ["red", "blue", "green", "black", "white"]


def find_in_lexicon(text, lexicon): #Rule-based Extraction

    # UPDATED: Use the improved matching function
    result = find_match_in_lexicon(text, lexicon)

    if result is not None:
        return result[0]

    return None

    # Original matching explanation:
    # canonical = key , synonms = values
    # Regex ---> \w == hrof w arkam w underscore w unicode
    # hena bat2aked en mash ay harf aw rakam aw underscore abl aw ba3d el word

    # print("WORD:", repr(word))
    # print("PATTERN:", repr(pattern))
    # print("MATCH:", re.search(pattern, text, re.IGNORECASE))
    # searching on the first place matches the pattern


def normalize_text(text):
    normalized = text.lower()
    normalized = re.sub(r"[\u064B-\u065F]", "", normalized) #we used re.sub not text.replace to substitute a big range in one pattern not sign by sign
    normalized = re.sub(r"[أإآ]", "ا", normalized) #[] means choose only one char from this brackets
    normalized = " ".join(normalized.split()) #split()--->split the words and put them in a list
                                              #" ".join()--->put the words in a list toghether in one string the a one whitespace between them
                                              #strip()--->remove the whitespace from the start and end only
    return normalized


def normalize_with_mapping(text):
    normalized_chars = []
    positions = []

    for i, char in enumerate(text): #i-->index, char-->the letter in this place

        if re.fullmatch(r"[\u064B-\u065F]", char): #asks if this char is tashkil from this range

            if positions and normalized_chars[-1] != " ": #[-1]-->last element in the list

                start, _ = positions[-1] #Tuple unpacking--> betraga3 akher haga khazntaha gowa el positions bs fi Tubels
                positions[-1] = (start, i+1) #position of the letter and el tashkil bta3ha

            continue

        if char.isspace(): #asks if this char is whitespace or tab

            if normalized_chars and normalized_chars[-1] != " ": #if the the last char in the list is not space

                normalized_chars.append(" ")
                positions.append((i, i + 1))

            elif normalized_chars and normalized_chars[-1] == " ": #if the last char in the list is space

                start, _ = positions[-1]
                positions[-1] = (start, i + 1)

            continue

        normalized_char = char.lower() #if the char is not tashkil aw space
        normalized_char = re.sub(r"[أإآ]", "ا", normalized_char)

        # UPDATED: Handle Unicode characters that expand
        # into more than one character after lowercasing.

        for normalized_letter in normalized_char:
            normalized_chars.append(normalized_letter)
            positions.append((i, i + 1))

    if normalized_chars and normalized_chars[-1] == " ":
        normalized_chars.pop()
        positions.pop()

    return "".join(normalized_chars), positions


# NEW: Find all matching words instead of only the first match.

def find_all_matches(text, lexicon):

    matches = set()

    for canonical_name, synonyms in lexicon.items():

        for word in synonyms:

            normalized_word = normalize_text(word)

            if not normalized_word:
                continue

            pattern = r"(?<!\w)" + re.escape(normalized_word) + r"(?!\w)"

            # finditer returns all matching occurrences.
            # Example: Red Red Dress --> two red matches.

            for match in re.finditer(pattern, text, re.IGNORECASE):

                matches.add(
                    (canonical_name, match.start(), match.end())
                )

    # Sort by length to prefer longer matching words.
    # Example: t-shirt instead of shirt.
    # Example: baby blue instead of blue.

    ordered_matches = sorted(
        matches,
        key=lambda item: (
            -(item[2] - item[1]),
            item[1],
            item[0]
        )
    )

    selected = []

    for candidate in ordered_matches:

        _, start, end = candidate

        # Check if the current match overlaps another match.

        overlaps = any(
            start < existing_end and end > existing_start
            for _, existing_start, existing_end in selected
        )

        if not overlaps:
            selected.append(candidate)

    # Return matches in their original text order.

    return sorted(selected, key=lambda item: item[1])


def find_match_in_lexicon(text, lexicon):

    # UPDATED: Use all matches while preserving
    # the original canonical label priority.

    matches = find_all_matches(text, lexicon)

    for canonical_name in lexicon:

        for match in matches:

            if match[0] == canonical_name:
                return match

    return None


def extract_attribute(normalized, positions, original, lexicon, attribute):

    result = find_match_in_lexicon(normalized, lexicon)

    if result is None:
        return None, None

    canonical_name, start, end = result

    original_start = positions[start][0]
    original_end = positions[end - 1][1]

    span = SourceSpan(
        attribute=attribute,
        text=original[original_start:original_end],
        start=original_start,
        end=original_end,
        source_field=SourceField.TITLE
    )

    return canonical_name, span


# NEW: Extract all source spans for the selected canonical claim.

def extract_attribute_spans(
    normalized, positions, original, lexicon, attribute
):

    matches = find_all_matches(normalized, lexicon)

    canonical_name = None

    # Preserve the original lexicon priority.

    for name in lexicon:

        if any(match[0] == name for match in matches):

            canonical_name = name
            break

    if canonical_name is None:
        return None, []

    spans = []

    for name, start, end in matches:

        # Only return spans belonging to the selected claim.

        if name != canonical_name:
            continue

        original_start = positions[start][0]
        original_end = positions[end - 1][1]

        span = SourceSpan(
            attribute=attribute,
            text=original[original_start:original_end],
            start=original_start,
            end=original_end,
            source_field=SourceField.TITLE
        )

        spans.append(span)

    return canonical_name, spans


# NEW: Detect English, Arabic, Mixed and Unknown languages.

def detect_language(text):

    # searching on a specific range of arabic unicode

    has_arabic = any(
        char.isalpha() and "\u0600" <= char <= "\u06FF"
        for char in text
    )

    has_english = bool(
        re.search(r"[A-Za-z]", text)
    )

    if has_arabic and has_english:
        return LanguageTag.MIXED

    elif has_arabic:
        return LanguageTag.AR

    elif has_english:
        return LanguageTag.EN

    else:
        return LanguageTag.UNKNOWN


def extract_simple(listing: ListingInput):

    original_title = listing.seller_title

    normalized, positions = normalize_with_mapping(original_title)

    # UPDATED: Extract all product type source spans.

    product_type, type_spans = extract_attribute_spans(
        normalized, positions, original_title, clothes_lexicon,
        AttributeName.PRODUCT_TYPE
    )

    # Do not interpret a lexicalized product name (e.g. Arabic lipstick) as a color.
    # Mask only recognized type spans while retaining normalized offsets.
    color_chars = list(normalized)
    for _, start, end in find_all_matches(normalized, clothes_lexicon):
        color_chars[start:end] = " " * (end - start)
    color_text = "".join(color_chars)
    color, color_spans = extract_attribute_spans(
        color_text, positions, original_title, colors_lexicon,
        AttributeName.COLOR
    )

    flags = []
    for attr, lexicon in (("TYPE", clothes_lexicon), ("COLOR", colors_lexicon)):
        if len({m[0] for m in find_all_matches(color_text if attr == "COLOR" else normalized, lexicon)}) > 1:
            flags.append(attr + "_AMBIGUOUS")
            if attr == "TYPE": product_type, type_spans = None, []
            else: color, color_spans = None, []
    if product_type is None and "TYPE_AMBIGUOUS" not in flags:
        # A title containing only color words can be genuinely missing a type.
        # Other unmatched words do not prove a type claim; conservatively flag uncertainty.
        residual = list(normalized)
        for _, start, end in find_all_matches(normalized, colors_lexicon):
            residual[start:end] = " " * (end - start)
        if any(c.isalnum() for c in residual):
            flags.append("TYPE_UNMAPPED")
    if color is None and "COLOR_AMBIGUOUS" not in flags and re.search(r"(?:\bcolou?r\s*[:=]|اللون\s*[:=])", normalized):
        flags.append("COLOR_UNMAPPED")
    spans = []

    # extend adds all elements from another list.

    spans.extend(type_spans)
    spans.extend(color_spans)

    # UPDATED: Detect mixed and unknown languages.

    language = detect_language(original_title)

    return TextClaims(
        listing_id=listing.listing_id,
        claimed_type=product_type,
        claimed_color=color,
        source_spans=spans,
        language_tag=language, extraction_flags=flags
    )


class RealNLPProvider:

    meta = ProviderMeta(
        provider_name="real_nlp",
        mode=ProcessingMode.REAL,
        is_stub=False,
        note="Deterministic bilingual title lexicon and regex; not a trained NLP model"
    )

    def extract(self, listing_input: ListingInput) -> TextClaims:

        result = extract_simple(listing_input)

        # UPDATED: Include provider metadata in TextClaims.

        return result.model_copy(
            update={"provider_meta": self.meta}
        )


#Normalization ---> معناه إننا نوحّد شكل النص قبل ما نبحث فيه
#Types&Steps of Normalization:- 1-Lowercasing 2-Arabic Diacritics Removal 3-Alef Normalization 4- Whitespace Normalization 5-Unicode Normalization
#Note:-NFKC مش مجرد إزالة تشكيل أو توحيد همزات، وممكن يغيّر بعض الرموز كمان؛ علشان كده لازم نختبره قبل ما نعتمده.
#Steps:- 1-Normalization 2-Lexicons 3-Regex 4-Extracted text claim
#Component    وظيفته                    مثال
#Normalization    يوحّد شكل النص      أحمر → احمر
#Lexicon    → redيعرف الكلمات والمرادفات         احمر
#Regex    يحدد هل الكلمة موجودة في النص بالشروط المطلوبة    يلاقي red لكن مش reddish
#Extraction    يجمع النتيجة النهائية    claimed_color = red


# NEW NOTES:

# re.search() --> returns the first match.
# re.finditer() --> returns all matches.
# set() --> removes duplicate matches.
# Overlapping Matches --> prefer the longest matching phrase.
# Repeated Source Spans --> preserve all occurrences of the selected claim.
# Language Detection --> en, ar, mixed, unknown.
# Provider Metadata --> identifies the provider producing the output.
# model_copy() --> creates a copy of a Pydantic model with updated fields.
