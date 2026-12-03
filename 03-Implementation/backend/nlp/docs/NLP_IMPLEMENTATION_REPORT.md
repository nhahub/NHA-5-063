# M1 NLP implementation and change report

Preserved M1's original six Python files under `contributions/member1_original/`; all six match original Day 5 NLP ZIP (see `evidence/completion/member1_source_comparison.json`). Production `app/providers/real_nlp.py`, `real_mismatch_nlp.py`, and `canonical.py` remain active. No model training or new transformer. Rule-based English/Arabic/mixed title normalization, exact/synonym regex extraction, original Python code-point spans, language detection, missing/unmapped/ambiguous flags, canonical mapping adapter and deterministic mismatch reasons retained.

## Actual fixes

- Lexicalized Arabic lipstick `أحمر شفاه` previously produced a spurious red claim, and `أحمر شفاه وردي` became ambiguous. Recognized product-name spans are masked only for color extraction while original offset mapping remains unchanged. A separate red/pink claim outside that phrase remains extractable.
- Added literal frozen-source color aliases Cream -> white, Rose -> pink, Tan -> brown, Steel/Metallic -> grey_silver; standalone Skin excluded because it overlaps product language. Explicit `other` is recognized as a canonical literal, never as default for unmapped words.
- Added 26 mock bilingual title/visual fixtures, exact span tests, all-five canonical agreement, and API regression for lipstick. Mock visual inputs do not prove real image classification. No gold changed to match outputs.
- Added 12 unadmitted bilingual manual-title drafts in `nlp/fixtures/bilingual_manual_drafts.csv`. They have no assigned held-out image or human label; M1/M2/M6 owner review needed. They are not test-set additions.

Actual sample outputs for all 26 cases in `evidence/completion/nlp_sample_outputs.json`; 59 focused tests passed in 0.32s including release gate checks; final suite 653 passed. Deterministic comparator also passed 12,219 scoped synthetic checks. Mapping unchanged `cc89b9419c8d`. Owner acceptance remains pending.
