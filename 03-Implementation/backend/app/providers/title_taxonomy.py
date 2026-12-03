"""Runtime-only lexical interpretation of conflicting M2 article labels.

Source CSVs, per-product labels, model weights and evaluation splits are unchanged.
These explicit semantic decisions are candidate integration rules, not a correction
of the historical catalog or a new independent evaluation. No image or seller
category is used to select the text claim.
"""
from .canonical import key

VERSION = 'title-taxonomy-v1'
# The target and corresponding composite row are checked at startup. Free Gifts
# and inconsistent source records do not redefine a plain product noun.
RULES = (
    ('Tshirts', 'Topwear', 'Apparel', 'apparel', ('t-shirt','t-shirts','tshirt','tshirts','t shirt','t shirts','tee','tees','تيشيرت','تي شيرت')),
    ('Belts', 'Belts', 'Accessories', 'accessories', ('belt','belts','حزام','احزمة')),
    ('Clutches', 'Bags', 'Accessories', 'accessories', ('clutch bag','clutch bags','clutches')),
    ('Handbags', 'Bags', 'Accessories', 'accessories', ('handbag','handbags','hand bag','hand bags','حقيبة يد')),
    ('Laptop Bag', 'Bags', 'Accessories', 'accessories', ('laptop bag','laptop bags','حقيبة لابتوب')),
    ('Perfume and Body Mist', 'Fragrance', 'Personal Care', 'personal care', ('perfume and body mist','perfume','perfumes','body mist','عطر')),
    ('Scarves', 'Scarves', 'Accessories', 'accessories', ('scarf','scarves','وشاح')),
    ('Ties', 'Ties', 'Accessories', 'accessories', ('necktie','neckties','tie','ties','ربطة عنق')),
    ('Wallets', 'Wallets', 'Accessories', 'accessories', ('wallet','wallets','محفظة')),
)
# Additional precise names used in the supplied seller demo or common apparel
# vocabulary, backed by a unique source article mapping. Deliberately not a
# blanket expansion of generic words such as "compact", "ring", or "tops".
UNAMBIGUOUS_ARTICLES = (
    ('Flip Flops', 'footwear', ('flip flop','flip flops','flip-flop','flip-flops')),
    ('Sandals', 'footwear', ('sandal','sandals')),
    ('Formal Shoes', 'footwear', ('formal shoe','formal shoes')),
    ('Shoe Laces', 'accessories', ('shoe lace','shoe laces','shoelace','shoelaces')),
    ('Shoe Accessories', 'accessories', ('shoe accessory','shoe accessories')),
    ('Jeans', 'apparel', ('jeans',)),
    ('Sweatshirts', 'apparel', ('sweatshirt','sweatshirts')),
    ('Shorts', 'apparel', ('shorts',)),
    ('Blazers', 'apparel', ('blazer','blazers')),
    ('Leggings', 'apparel', ('leggings',)),
    ('Sweaters', 'apparel', ('sweater','sweaters')),
    ('Sunglasses', 'accessories', ('sunglasses',)),
    ('Nail Polish', 'personal care', ('nail polish',)),
    ('Lip Gloss', 'personal care', ('lip gloss',)),
    ('Mascara', 'personal care', ('mascara',)),
)
# A wristband could be fashion or sporting goods. Do not force one class.
HELD = {'wristband': ('wristband','wristbands')}

def build_title_rules(mapping):
    aliases, targets = {}, {}
    for article, sub, master, target, words in RULES:
        composite = mapping.composite.get(tuple(map(key, (article, sub, master))), set())
        if target not in {c for c, _ in composite} or target not in mapping.categories:
            raise ValueError(f'{VERSION}: source composite no longer supports {article}')
        aliases[article] = list(words)
        targets[article] = {target}
    for article, target, words in UNAMBIGUOUS_ARTICLES:
        if mapping.resolve(article, 'type') != (target, None):
            raise ValueError(f'{VERSION}: unique source article changed: {article}')
        aliases[article] = list(words)
        targets[article] = {target}
    for label, words in HELD.items():
        aliases[label] = list(words)
        targets[label] = set(mapping.types.get('wristbands', ()))
        if len(targets[label]) < 2:
            raise ValueError(f'{VERSION}: held source conflict has changed')
    return aliases, targets
