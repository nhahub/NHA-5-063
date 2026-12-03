clothes_lexicon ={
    "dress": ["dress", "dresses", "فساتين", "فستان"],
    "shirt": ["shirt", "shirts", "قمصان", "قميص"],
    "tshirt": ["t-shirt", "tshirt", "tee", "تيشيرت", "تي شيرت"],
    "pants": ["pants", "trousers", "بنطلون", "بناطيل"],
    "jacket": ["jacket", "جاكيت"],
    "skirt": ["skirt", "تنورة", "جيبة"],
}
# Additional exact aliases anchored in Samah's articleType vocabulary.
clothes_lexicon.update({
    "casual shoes": ["casual shoes"],
    "shoes": ["shoe", "shoes", "حذاء", "احذية"],
    "sports shoes": ["sports shoes", "sneakers"],
    "watches": ["watch", "watches", "ساعة"],
    "deodorant": ["deodorant", "مزيل العرق"],
    "free gifts": ["free gift", "free gifts", "هدية مجانية"],
})

# Explicit generic and detailed aliases; no inference from per-product labels.
clothes_lexicon.update({
    "handbags": ["handbag", "handbags", "حقيبة يد"],
    "bags": ["bag", "bags", "حقيبة", "شنطة"],
    "backpacks": ["backpack", "backpacks", "حقيبة ظهر"],
    "lipstick": ["lipstick", "احمر شفاه", "روج"],
    "perfume and body mist": ["perfume", "perfume and body mist", "عطر"],
    "footballs": ["football", "footballs", "كرة قدم"],
    "apparel": ["apparel"], "footwear": ["footwear"],
    "accessories": ["accessories"], "personal care": ["personal care"],
})

# Explicit canonical label, not a default for unknown products.
clothes_lexicon["other"] = ["other"]
