# Canonical mapping specification

Authoritative `data/mapping/` CSVs, mapping version `cc89b9419c8d`. `app/providers/canonical.py::CanonicalMapping` is the single comparison-boundary implementation. `master_5` target index order from `target_labels.csv` (not alphabetical):

| Index | Class |
| --- | --- |
| 0 | accessories |
| 1 | apparel |
| 2 | footwear |
| 3 | personal care |
| 4 | other |

Separate `colour_family` vocabulary: beige_nude, black, blue, brown, gold, green, grey_silver, multi, orange, pink, purple, red, unknown, white, yellow. Color class index order is not supplied; model must declare it in its freeze record. `multi` and `unknown` can be dataset labels; the mismatch boundary abstains for them rather than pretending a unique color. Exact recognized aliases normalize case/whitespace/hyphens and preserve original title spans and diagnostic detail flags. Unknown labels do not map to `other`; explicit source-mapped `other` is a legitimate class. Conflicting article keys produce `AMBIGUOUS`; no frequency or visual answer-based disambiguation. Examples: shirt/dress -> apparel, sneakers -> footwear; Navy Blue -> blue, Charcoal -> black, Cream -> white. No new label assignment to any frozen row.

Ambiguous type keys (source-supported alternatives):

| Normalized key | Candidate master_5 |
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

Six missing composite tuples are recorded in `review/mapping_discrepancies.csv`. Original labels remain frozen pending decision; see HUMAN_REVIEW_PACKET.md. A master_5 model cannot distinguish detailed types within one master class. Test: `tests/test_day6_integration.py`, `tests/test_three_member_nlp.py`, `qa/evaluation/test_release_gate.py`; evidence `evidence/final_precv/cross_role_candidate.log` (43,670 crosschecks, 0 color discrepancies) and `regression_candidate.log`.
