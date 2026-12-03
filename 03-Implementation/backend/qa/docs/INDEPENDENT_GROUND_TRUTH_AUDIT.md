# Blinded ground truth audit — automated/preliminary, not human signoff

60 unique manual cases, 60 unique source product IDs in the frozen test split; source image basename, manifest joins, label vocabulary, approved verdict equality and full listing aggregate verified. Approved category 52, color 32, full listing 32; 32 fully approved, 20 partial, 8 wholly held. M4 original user-attested delegated approval and file hashes preserved. Not a newly independent human review. All 60 original source images were extracted and visually inspected through `evidence/completion/blinded_visual_sheet_1.jpg` to `_3.jpg`, before any real model predictions; no real predictions available. Source references and historical candidate labels were available, so blindness is to model output, not to earlier labels.

## Disagreement and review records

`review/independent_disagreement_register.csv`: 49 historical reference-versus-observed/proposed attribute entries plus six new AI review requests = 55 rows. These are not 55 confirmed labeling errors. `review/owner_review_queue.csv`: 36 held attribute rows + six new proposals (42 rows). Five unique previously approved cases receive six proposed holds; no approved label or mask changed.

| Case | Attribute | Current approved label / verdict | Reason for proposed hold |
| --- | --- | --- | --- |
| MAN-000002 | color | orange / mismatch | Printed garment appears multicolored; target orange may not be uniquely identifiable. |
| MAN-000013 | color | brown / match | Rust/red-brown stole needs a consistent target-color policy. |
| MAN-000015 | color | gold / match | Makeup pan appears bronze/peach; distinction between gold and skin-tone shade needs confirmation. |
| MAN-000042 | category | personal care / match | Physical deodorant vs dataset Free Gifts/other; confirm consistent object-versus-source taxonomy. |
| MAN-000054 | category | accessories / match | Socks have apparel/accessories mapping ambiguity; confirm physical category policy. |
| MAN-000054 | color | brown / mismatch | Dark brown versus black is visually ambiguous in the source image. |


An authorized human adjudicator should inspect source images and policy, then record `RETAIN_EXISTING` with rationale or authorize a new version if a label/eligibility changes. `evaluation/qa_review_signoff_PENDING.json` is intentionally unsigned. Actual manual-evaluation CLI rejects incomplete signoff. Earlier approvals remain intact, not falsely attributed to M6. If any changed label, version approved ground truth and register, re-freeze before predictions. No model prediction used to create these proposals.

`review/nlp_claim_gold_PENDING.csv` is a separate title-claim candidate set; fields named gold and approval intentionally blank/pending. Visual labels are not title gold. No independently approved bilingual real title gold yet; all existing manual titles English. New bilingual drafts are not admitted.
