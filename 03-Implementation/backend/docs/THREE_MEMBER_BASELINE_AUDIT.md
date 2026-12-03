# Three-member baseline audit
Primary: SmartListing_Unified_Latest_Backend_M4.zip. Fresh Linux Python 3.13.5 run: `python -m pytest -q tests qa/evaluation` — 583 passed in 21.46s. Raw log in evidence/completion/baseline.log. Default settings STUB/STUB; demo explicitly REAL_NLP/SQLITE, CV remains mock. Provider schemas: app/schemas.py, app/providers/interfaces.py. SQLite migration and repository remain M2/M4 boundary.

| Owner | Deliverable | Baseline status | Source |
|---|---|---|---|
| M1 | Bilingual title extraction and spans | COMPLETE AND VERIFIED | app/providers/real_nlp.py, app/lexicons, tests |
| M1 | Canonical mismatch comparison | COMPLETE AND VERIFIED | app/providers/canonical.py, real_mismatch_nlp.py |
| M1 | Owner acceptance / blind authored cases | REQUIRES HUMAN REVIEW | contributions/member1_original |
| M2 | Frozen splits, mappings, quarantine | IMPLEMENTED BUT UNVERIFIED | clean, data/mapping |
| M2 | Synthetic fixtures and provenance | IMPLEMENTED BUT UNVERIFIED | synthetic |
| M2 | Manual cases and existing M4 approval | REQUIRES HUMAN REVIEW | review, approval_M4.json |
| M2 | Detailed dictionary and provenance handoff | INCOMPLETE | data/docs |
| M2/M4 | SQLite repository | COMPLETE AND VERIFIED | app/repositories |
| M6 | Metrics and manifest evaluator | IMPLEMENTED BUT UNVERIFIED | qa/evaluation; strict input gates require audit |
| M6 | Independent human QA acceptance | REQUIRES HUMAN REVIEW | qa |
| M3 | Real CV, image quality, calibration | BLOCKED | no real model supplied |
| M5 | Streamlit and usability | BLOCKED | no frontend supplied |
| M4 | Overall routing/threshold policy | REQUIRES HUMAN REVIEW | docs/DECISION_REGISTER.md |
| All | Brand/gender/size/material/description extraction | OUT OF SCOPE | current user scope |

FRS reconciliation: original FR-002/007/008/021 include description; current user explicitly limits extraction/correction to title. FR-001 actual upload/decoding, FR-004/005/006 real visual evidence, FR-022 UI comparison remain dependent on M3/M5/M4. FR-009–017 rule/status behavior exists with mock visual evidence only. FR-018 numeric quality score not introduced. FR-019/020 routing remains provisional; FR-023–025 durable decision flow exists. Task breakdown v1.2 assigns blind case drafting M1/M5, curation M2 and adjudication M6; 60 cases are below target up to 100, no new human labels fabricated. Deadline as supplied: Nov 30 implementation, Dec 4 reporting.

Checklist: verify source bytes and frozen manifests; regenerate synthetic audit in evidence only; validate manual masks; inspect mapping and NLP outputs; tighten official evaluation provenance; run regression and HTTP smoke; document and package. Historical source snapshots are reference only; active app/ and data/mapping remain authoritative.
