> **Historical snapshot.** For current implementation and status, see `docs/OPEN_DECISIONS_AND_BLOCKERS.md`. Prior counts, configuration, labels and proposed policies below are not current release claims.

# Decision Register (Day 1) — nothing here is approved unless the FRS/team says so
Sources: Reconciled Delivery Plan v1.2 (16 Nov 2026). The separate FRS / Revised Scope / Planning documents were NOT supplied; items marked **LOOKUP PENDING** must be checked against them — no official definition is invented.

| ID | Item | Status | Interim handling in code | Owner / due |
|---|---|---|---|---|
| Q-01 | Queue routing for a single MAJOR mismatch | OPEN (plan proposes NEEDS_REVIEW, pending approval) | `ReviewPolicy.single_major_routes_to = NEEDS_REVIEW`, configurable; see `POLICY_REVIEW_Q01_Q02.md` | M4, 18 Nov |
| Q-02 | Priority with mixed-severity findings | OPEN (plan proposes maximum safety priority) | `MAX_SEVERITY`; two MAJORs also → NEEDS_REVIEW (`multiple_major_routes_to`, alt HIGH_PRIORITY) | M4, 18 Nov |
| IN-01 … IN-04 | Interpretation items cited by the plan ("IN-01–04 decisions") | OPEN — **LOOKUP PENDING** (meaning not in supplied documents) | none; not encoded | M4 + M6, 18–20 Nov |
| D-05 | Final five supported categories | OPEN (M2 proposes after EDA) | free-text type/color; none hardcoded | M2, 18–20 Nov |
| D-06 | Type Group & Color Family vocabularies | OPEN (M2 tables, M1 aliases) | free-text labels | M2/M1 |
| D-07 | seller_description optional vs required | OPEN — PROPOSED optional | optional, marked provisional | M4/FRS |
| D-08 | Final review-state names | PROPOSED READY / NEEDS_REVIEW / HIGH_PRIORITY | as proposed | M4 vs FRS wording |
| D-09 | Image upload limits (size, MIME) | OPEN (NFR, due 19 Nov) | none enforced; ref is opaque | M4, 19 Nov |
| D-10 | Title/description length limits | OPEN | placeholders 300 / 2000 | M4, 19 Nov |
| D-11 | Optional mismatch-classifier comparison required? | OPEN (only if FRS/supervisor requires; +4 h, M2) | not implemented | M4/M2, 17 Nov |
| D-12 | Persist VisualEvidence/TextClaims too, or only assessment? | OPEN | repo stores listing/assessment/fixes only | M4+M2 |
| D-13 | Severity/status enum spellings & status↔severity coupling | PROPOSED | as in `enums.py` / MismatchFinding | M1+M4 |
| D-14 | Routing of MISSING claim (FR-018 Quality Score / missing attributes scope) | OPEN — **LOOKUP PENDING** | MISSING stays READY but flagged `*_TEXT_CLAIM_ABSENT` (not proof of match) | M4 |
| D-15 | Seller-decision retention & edit semantics | OPEN (due 19 Nov) | schema only; route 501 | M4 |
| D-16 | NFR acceptance thresholds (API p95, CV latency, etc.) | OPEN — proposed measure-and-ratify | none | M4/M3, 19 Nov |
| D-17 | Contract version `1.0.0-draft` | PROPOSED | | M4 |
| D-18 | Q-02 sub-question: multiple MAJOR → HIGH_PRIORITY? | OPEN (Day 2) | default NEEDS_REVIEW; alt preset available | M4/team |
| D-19 | Day-2 API behaviour changes (error codes, `/review-queue` stub demo, decisions 404-before-501) | PROPOSED, needs M5/M6 acknowledgement | see API_CONTRACT changelog | M4 |
| D-20 | Persist history of assessments (replace vs version) | OPEN | repository doc says "upsert, versioning is OPEN" | M2+M4 |
| D-21 | Should `provider_issues` become part of ListingAssessment/ListingResponse? | OPEN | currently API-envelope only (no schema change) | M4 + M2 + M5 |
| D-22 | Image-quality flags (BLURRY/LOW_RESOLUTION/LOW_BRIGHTNESS) force review | PROVISIONAL (plan s.15 "blur goes to review"); tagged `PROV-IMAGE-QUALITY-FLAG-TO-REVIEW` | `IMAGE_QUALITY_FLAGS` in config.py | M4 + M3 |
| D-23 | Provider timeout value | OPEN — placeholder 10 s, NOT measured | `Settings.provider_timeout_seconds` | M4/M3, 19 Nov (NFR) |
| D-24 | Unsupported prediction category handling | OPEN (needs D-05) — mechanism exists, inactive by default (`supported_product_types=None`); when set, treated as UNKNOWN + flag | orchestrator `_downgrade_unsupported` | M2 + M4 |
| D-25 | Missing PRODUCT TYPE claim may be READY? (same default as missing color) | OPEN (FR-018 LOOKUP PENDING) | `missing_claim_routes_to=READY`, flagged | M4 + team |
| D-26 | Queue ordering (HIGH_PRIORITY first, oldest first) & paging limits | PROPOSED | in repository docs + contract test | M2 + M4 |
| D-27 | Partial evidence kept when one provider fails (e.g. VisualEvidence when NLP fails) | PROPOSED (safe, marked via flags) | orchestrator | M4 + M5 |
| D-28 | `provider_issues`/`execution`/`policy` stay in the API envelope only | PROPOSED (supersedes D-21 wording) | not part of the seven schemas | M4 + M2 |
Day 3 note: every routing rule is now reported per response with its category (APPROVED_INVARIANT / PROVISIONAL / UNRESOLVED). Nothing was finalized.
| D-29 | Confidence threshold for specific corrections | OPEN — placeholder `min_confidence=0.70`, NOT calibrated/approved | `SuggestionConfig` | M3 (validation-only calibration) + M4 |
| D-30 | Allow product-type title replacement (vs review note) | OPEN — default off | `allow_type_replacement=False` | team |
| D-31 | Suggest anything for a MISSING claim (business rule) | OPEN — default off (observation only) | `suggest_missing_attribute=False` | team / FRS FR-018 (LOOKUP PENDING) |
| D-32 | Image-quality flags that block suggestions | PROVISIONAL (BLURRY, LOW_RESOLUTION, LOW_BRIGHTNESS) | `blocking_image_flags` | M3 + M4 |
| D-33 | Span offset semantics = Python code-point indexes on the ORIGINAL seller_title | PROPOSED (Kenzy must confirm; JS/UTF-16 consumers differ) | `verify_span` | M1 + M4 |
| D-34 | Meaning of ACCEPT on a REVIEW_NOTE (acknowledge, no text change) and EDIT-unchanged rejection | PROPOSED | `decision_service.py` | M4 + M5 + team |
| D-35 | Real display vocabulary (canonical value → word per language) replacing `DEMO_VOCABULARY` | OPEN (tied to D-05/D-06) | `DisplayVocabulary` | M2 (tables) + M1 (aliases) |
| D-36 | Queue severity ranking (UNKNOWN below MAJOR) and sort options | PROVISIONAL (Q-02-related) | `review_queue.py` | M4 + team |
| D-37 | Which attributes are REQUIRED claims (`required_attributes`) | OPEN — default none | `ReviewPolicy` | team / FRS |
| D-38 | Persist `suggestion_skipped` observations and engine/template version with the assessment? | OPEN (currently API-only, not stored) | — | M2 + M4 |
| D-39 | Suggestion regeneration policy on re-assess (replace stored fixes; old ids disappear) vs keep history | PROPOSED: replace (stub) / OPEN for durable | repository docs | M2 + M4 |
Day 4 note: no unresolved policy was finalized; all new rules are PROPOSED/OPEN and reported per response (`policy.rules_applied`, `suggestion_policy`).


## Day 5 unresolved items (2026-11-20)
- BLOCKED: Samah SQLite archive not included in uploaded files; schema/repository contract cannot be verified.
- OPEN: `master_5` has 6 observed labels including one validation-only `home`, while project selects five categories. Confirm inclusion/exclusion mapping and ownership before change.
- OPEN: Q-01/Q-02 review policy still provisional.


## Day 5 database integration
- SQLITE mode added; owned database migrations and FK checks retained.
- OPEN: status projection from accepted/edited/ignored decision events; stored fix status remains PROPOSED.
- OPEN: `home` in validation set despite 5-category target.
- Q-01/Q-02 remain open, no owner signoff inferred.


## Day 6 checkpoint (supersedes historical implementation status, not approvals)

Confirmed later directions: `master_5`, `colour_family`, title-only NLP, real NLP/rules and SQLite, mock CV until verified. No supervisor signoff inferred. Q-01/Q-02 remain OPEN: existing one/multiple Major -> NEEDS_REVIEW, cross-master mismatch Major; FRS different-group Critical and two Major escalation not reconciled. Missing optional claim READY/MISSING conflicts with FRS §12.2 if missing detection retained; pending team approval. M1 low-confidence boundary 0.70 provisional (not scientifically validated). Canonical ambiguous/unmapped labels -> uncertain rather than guessing; exact aliases are implementation choices for owner review. D12/raw evidence retention and decision history presentation pending. No new migration, score, or external publishing. M2/M6: six composite mapping gaps and manual label/admission discrepancies; no silent fixes. M3: verified CV, threshold freeze and real prediction files missing. M5: UI integration and demo verification pending. See KNOWN_LIMITATIONS.md.
