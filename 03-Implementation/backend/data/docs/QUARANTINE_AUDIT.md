# Quarantine audit

Fresh image-byte verification: PASS. Source image count 44,419; 334 cross-split raw-byte hash groups; every member of each such group quarantined (749 rows); clean count 43,670. No ID reassignment or image alteration. The old source archives and metadata remain unchanged. Code verified quarantine set equals the complete union of original cross-split exact groups. Zero retained cross-split exact SHA-256 and zero decoded-RGB duplicate groups (EXIF-transposed RGB with dimensions included in the pixel hash).

| Split | Before | Quarantined | After |
| --- | --- | --- | --- |
| train | 31093 | 350 | 30743 |
| val | 6663 | 196 | 6467 |
| test | 6663 | 203 | 6460 |

## Category effect

| Split | Class | Before | After | Removed | Removal rate |
| --- | --- | --- | --- | --- | --- |
| train | apparel | 14952 | 14620 | 332 | 2.22% |
| train | footwear | 6484 | 6484 | 0 | 0.00% |
| train | accessories | 7904 | 7889 | 15 | 0.19% |
| train | personal care | 1659 | 1656 | 3 | 0.18% |
| train | other | 94 | 94 | 0 | 0.00% |
| val | apparel | 3254 | 3066 | 188 | 5.78% |
| val | footwear | 1375 | 1374 | 1 | 0.07% |
| val | accessories | 1669 | 1663 | 6 | 0.36% |
| val | personal care | 345 | 344 | 1 | 0.29% |
| val | other | 20 | 20 | 0 | 0.00% |
| test | apparel | 3186 | 2995 | 191 | 5.99% |
| test | footwear | 1360 | 1359 | 1 | 0.07% |
| test | accessories | 1701 | 1693 | 8 | 0.47% |
| test | personal care | 399 | 397 | 2 | 0.50% |
| test | other | 17 | 16 | 1 | 5.88% |

Other has only 94 train, 20 validation and 16 test records after quarantine. Report macro-F1 and per-class support; do not balance validation/test by resampling. Within-split duplicates were not removed.

## Near-duplicate limitations

Existing equal-dHash screening: 614 cross-split candidate groups, 2,201 candidate images. Both counts and the candidate membership were reproduced from image bytes in this session; all decoded RGB cross-split duplicate groups were also reproduced as zero. See evidence/completion/dhash_reproduced.csv. Existing `near_duplicate/dhash_review_candidates.csv` and `manual_flagged.csv` are reviewable records; seven manual cases flagged, two restored and five held by prior M4 decision. This session did not visually adjudicate all 2,201 images or conduct nonzero Hamming-distance search. No automatic perceptual removal. Existing image manifest and quarantine bytes preserved.

Evidence: `evidence/completion/data_audit.json`; `clean/quarantine.csv`; `near_duplicate/report.json`; `review/owner_review_queue.csv`. Reproduce source archive audit with `python scripts/three_member_data_audit.py --source <original-folder>`. The initial strict archive-member check failed on three desktop.ini entries; the audit was corrected to report non-image members separately, then all JPEG checks passed. Initial failure retained in evidence.
