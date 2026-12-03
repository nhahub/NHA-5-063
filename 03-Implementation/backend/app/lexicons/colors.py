colors_lexicon = {
    "red": ["red", "حمراء",  "احمر", "أحمر"],
    "blue": ["blue", "navy","baby blue", "كحلي", "ازرق", "أزرق", "بيبي بلو", "سماوي" ],
    "green": ["green", "olive", "اخضر", "أخضر", "زيتي"],
    "black": ["black", "اسود", "أسود"],
    "white": ["white", "ابيض", "أبيض"],
    "pink": ["pink", "hot pink", "baby pink", "بينك", "وردي", "فوشيا", "بيبي بينك"],
    "yellow": ["yellow", "اصفر", "أصفر"],
    "brown": ["brown", "بني"],
}
# Additional exact aliases from M2 colour_mapping.csv (plus literal AR synonyms).
colors_lexicon.update({
    "grey_silver": ["grey", "gray", "grey melange", "silver", "رمادي", "فضي"],
    "beige_nude": ["beige", "nude", "بيج"],
    "purple": ["purple", "lavender", "mauve", "بنفسجي", "موف"],
    "orange": ["orange", "peach", "برتقالي", "خوخي"],
    "gold": ["gold", "bronze", "copper", "ذهبي", "برونزي"],
    "multi": ["multi", "multicolor", "multicolour", "multi color", "multi colour", "متعدد الألوان"],
    "unknown": ["unknown color", "unknown colour", "لون غير معروف"],
})
colors_lexicon["black"] += ["charcoal"]
colors_lexicon["white"] += ["off white"]
colors_lexicon["blue"] += ["navy blue", "turquoise blue", "teal"]
colors_lexicon["brown"] += ["coffee brown", "mushroom brown", "taupe", "rust"]
colors_lexicon["red"] += ["maroon", "burgundy"]
colors_lexicon["pink"] += ["magenta"]
colors_lexicon["green"] += ["sea green", "lime green", "fluorescent green", "khaki"]
colors_lexicon["yellow"] += ["mustard"]

# Exact synonyms present in the frozen source colour_mapping.csv. Skin is intentionally
# excluded as a standalone color token because it overlaps personal-care language.
colors_lexicon["white"] += ["cream"]
colors_lexicon["pink"] += ["rose"]
colors_lexicon["brown"] += ["tan"]
colors_lexicon["grey_silver"] += ["steel", "metallic"]
