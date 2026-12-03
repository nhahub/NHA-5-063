# Canonical mapping specification

Authoritative configuration: `data/mapping/*.csv`; mapping version `cc89b9419c8d`. All seven mapping files match the supplied original ZIP byte-for-byte (see `evidence/completion/mapping_source_comparison.json`). The runtime `CanonicalMapping` uses article and composite keys, explicit aliases and canonical classes; ambiguity is a set, never source-order or frequency based. No ID-specific label inference from held-out rows.

Master 5: apparel; footwear; accessories; personal care; other. Source `target_labels.csv` IDs: accessories=0, apparel=1, footwear=2, personal care=3, other=4. These are mapping IDs, not verified model output order. M3 must declare actual order.

Color vocabulary: beige_nude; black; blue; brown; gold; green; grey_silver; multi; orange; pink; purple; red; unknown; white; yellow. `multi` and `unknown` are preserved dataset values but are unusable as definite comparison claims at runtime. `colour_family` rather than `baseColour` is the comparison field.

## Ambiguous detailed mappings

| Detailed key | Candidate classes |
| --- | --- |
| belts | accessories, apparel |
| clutches | accessories, other |
| handbags | accessories, other |
| laptop bag | accessories, other |
| perfume and body mist | accessories, personal care |
| scarves | accessories, other |
| t shirt | accessories, apparel |
| ties | accessories, other |
| tshirt | accessories, apparel |
| tshirts | accessories, apparel |
| wallets | accessories, other |
| wristbands | accessories, other |

## Composite gaps (no automatic relabeling)

| Split | Product ID | Existing class / group | Disposition |
| --- | --- | --- | --- |
| val | 57699 | personal care / skin | Retain frozen label; owner review |
| val | 43285 | other / other - other | Retain frozen label; owner review |
| val | 40826 | other / other - other | Retain frozen label; owner review |
| test | 44016 | personal care / personal care - other | Retain frozen label; owner review |
| test | 12529 | footwear / sandals and flip flops | Retain frozen label; owner review |
| test | 37701 | other / other - other | Retain frozen label; owner review |


No baseColour-to-colour_family inconsistency across the 43,670 clean rows was found by the new cross-role check. Physical product versus Free Gifts source taxonomy, multi-color dominance, packaging color, and generic `other` policy remain review issues. M4 previously approved retaining the mapping, not a new resolution. Proposed corrections require M2/M4 and appropriate team approval before a new dataset version. `data/docs/DATA_DICTIONARY.md` covers the mapping columns. Do not interpret a missing mapping as Other.
