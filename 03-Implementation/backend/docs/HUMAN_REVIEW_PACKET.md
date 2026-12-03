> **PreCV historical baseline.** Current REAL implementation, evidence and partial M4 decisions: [REAL_MULTIMODAL_RELEASE.md](REAL_MULTIMODAL_RELEASE.md). Current frontend wiring: [FRONTEND_REAL_HANDOFF.md](FRONTEND_REAL_HANDOFF.md). Earlier CV-pending statements and counts below are retained for audit, not current status.

# M4 human review packet — UNSIGNED

Existing user-attested M4 approval preserved in `approval_M4.json`; this packet is AI-prepared recommendations, not new human/independent QA signoff. The user may approve technical decisions if authorized, but not impersonate a different or independent reviewer. No frozen labels edited. Review images from external `test.zip` and existing visual evidence sheets; source filenames below. Do not make decisions from model predictions or tune to test metrics.

## A. Six source composite gaps
Recommend retain existing frozen labels for now as explicitly documented exceptions (not inventing new mappings); user must choose source-taxonomy versus physical-object evaluation policy for Free Gifts. Any change requires versioned mapping/manifest and rehashing before training/testing.

| Split/ID | Source tuple | Frozen label/group | Suggested disposition / reason |
| --- | --- | --- | --- |
| val/57699 | Face Scrub and Exfoliator / Skin / Personal Care | personal care / skin | Source personal care/skin is plausible; missing composite only. |
| val/43285 | Backpacks / Free Gifts / Free Items | other / other - other | Physical backpack vs Free Gifts/other taxonomy; retain frozen source label until policy is approved. |
| val/40826 | Cushion Covers / Home Furnishing / Home | other / other - other | Home outside supported fashion classes; source other is plausible, not arbitrary fallback. |
| test/44016 | Body Wash and Scrub / Bath and Body / Personal Care | personal care / personal care - other | Source personal care plausible; detailed group not resolved by supplied tuple. |
| test/12529 | Flip Flops / Sandal / Footwear | footwear / sandals and flip flops | Source footwear plausible; sandal/flip-flop detail remains source-only. |
| test/37701 | Backpacks / Free Gifts / Free Items | other / other - other | Same Free Gifts ambiguity as 43285; apply a consistent policy. |

## B. Six new manual attribute review requests (five cases)
All six currently approved under old M4 record. Recommend *review actual image before deciding*; if ambiguous, HOLD that attribute in a new version rather than guessing. These are AI-proposed concerns, not a new independent visual finding. Retaining requires recorded reason; changing/holding needs newly versioned gold and admission masks. No changes applied here.

| Case / attribute | Title | Current label / verdict | Concern | Evidence |
| --- | --- | --- | --- | --- |
| MAN-000002 / color | Women Yellow loungewear and nightwear | orange / mismatch | Printed garment appears multicolored; target orange may not be uniquely identifiable. | test/52428.jpg; evidence/completion/blinded_visual_sheet_1.jpg |
| MAN-000013 / color | Women Rust stoles | brown / match | Rust/red-brown stole needs a consistent target-color policy. | test/35007.jpg; evidence/completion/blinded_visual_sheet_1.jpg |
| MAN-000015 / color | Women Bronze jewellery | gold / match | Makeup pan appears bronze/peach; distinction between gold and skin-tone shade needs confirmation. | test/55285.jpg; evidence/completion/blinded_visual_sheet_1.jpg |
| MAN-000042 / category | Men Brown makeup | personal care / match | Physical deodorant vs dataset Free Gifts/other; confirm consistent object-versus-source taxonomy. | test/54967.jpg; evidence/completion/blinded_visual_sheet_3.jpg |
| MAN-000054 / category | Men Silver small accessories | accessories / match | Socks have apparel/accessories mapping ambiguity; confirm physical category policy. | test/17394.jpg; evidence/completion/blinded_visual_sheet_3.jpg |
| MAN-000054 / color | Men Silver small accessories | brown / mismatch | Dark brown versus black is visually ambiguous in the source image. | test/17394.jpg; evidence/completion/blinded_visual_sheet_3.jpg |

If all six are held, arithmetic masks would become category 50, color 28, full listing 28 (subject to verified regeneration); these are hypothetical, not approved counts. Current counts remain 52/32/32. The official gate currently only accepts RETAIN_EXISTING against this register; a changed/held reference needs a versioned register, new masks/hashes and updated verification before official evaluation. Independent QA attestation remains separate.

## C. Technical decisions proposed for M4 review

| ID | Proposed choice (not approved) | Rationale |
|---|---|---|
| P01 / Q-01 | Single Major -> NEEDS_REVIEW | FRS §12.3 discussion proposal; never false READY |
| P02 / Q-02 | Higher queue priority wins; two Major -> HIGH_PRIORITY; Critical + low confidence -> HIGH_PRIORITY | FRS §12.2 specified two Major escalation, conflict precedence open |
| P03 | Retained missing supported claim -> NEEDS_REVIEW; don't invent a claim | FRS §12.2 explicit if retained |
| P04 | Cross-master type mismatch -> CRITICAL; same-master detail not detectable | FRS different-group intent; later master_5 scope limitation |
| P05 | Use FRS_CANDIDATE with P04, keep all status PROPOSED until signed decision recorded | Candidate tests pass; no silent change of defaults |
| P06 | 0.70 type/color provisional only; choose final values on validation after real CV | No calibrated threshold now |
| P07 / IN-01–04 | Nonblank title required; optional description unused by NLP; optional category until clarified; single JPEG/PNG, 10 MiB/20M pixels | Engineering defaults; approve explicitly or revise |
| P08 | Omit optional FR-018 numeric score; retain quality and missing checks | Avoid unapproved scoring weights; optional feature |
| P09 | Keep current API seven schemas; approve additive endpoints, explicitly reconcile FRS level/reason/queue presentation | No contract freeze inferred |
| P10 | Retain frozen dataset, source mapping exceptions documented; actual model indices from target labels | Avoid test-label edits; physical vs source taxonomy needs explicit policy |
| P11 | Approve evaluation protocol, not results; validation-only threshold freeze and separate real/manual/synthetic/NLP claims | No fabricated evaluation |
| P12 | Review 60 candidate title-claim rows separately, including missing/ambiguous labels | Required before NLP metrics, can occur before CV |

To record decisions: use `review/prec_v_decisions_PENDING.json` as a draft record (not consumed automatically). Enter real reviewer ID/date, individual choice and rationale. M4 technical approval is not independent QA. Changing gold labels or thresholds requires proper versioned files; no placeholder APPROVED status. Contract freeze, FRS amendment and supervisor signoff as applicable remain explicit. No need to wait for frontend to review these decisions.
