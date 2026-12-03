> **Historical snapshot.** For current implementation and status, see `docs/FRONTEND_INTEGRATION_HANDOFF.md`. Prior counts, configuration, labels and proposed policies below are not current release claims.

# UI API Handoff — Rowan (Streamlit) — Day 4
Contract `1.0.0-draft` rev `2026-11-19-r3` (candidate). Base `http://127.0.0.1:8000`, Swagger `/docs`. `requests` is enough. **All data below is STUB output (deterministic fixtures), not real recognition.** Samples use a frozen timer (`duration_ms: 0.0`); real runs report measured time. Full machine-readable samples: `examples/api/*.json`, `examples/scenarios_day3.json` (24 scenarios incl. suggestions).

## What is supported
| Route | Status |
|---|---|
| `GET /health` | functional (`application_status`, `provider_readiness`, `real_integrations`) |
| `POST /assess` | **stub** — assessment + suggestions |
| `GET /listings/{id}` | stub, **non-durable** (assessment + suggestions + views) |
| `GET /review-queue?state=&sort=&limit=&offset=` | **stub preview, non-persistent** |
| `POST /listings/{id}/decisions` | validates, then **501** — decision is NOT saved/applied/published |
Always show `banner` while `mode == "STUB"`. Review states are PROVISIONAL (`review_policy_status: "PROPOSED"` ⇒ label them "preliminary").

## How to render suggestions
`suggested_fixes[i]` ↔ `suggestion_views[i]` (same order). `suggestion_views[i].kind`:
- `REPLACEMENT` → `proposed_text` is a **proposed title** → show Before (`original_text`) / After (`proposed_text`) with "Accept / Edit / Ignore".
- `REVIEW_NOTE` → `proposed_text` is a **note for the seller, NOT a title** → show as an info/warning box; Edit lets the seller type their own title. Never put a REVIEW_NOTE into a title field.
`status` is always `PROPOSED` today. Never say the seller is wrong ("Possible issue" wording). `suggestion_skipped` explains why there is none (not persisted; present on `/assess` only), e.g. `LOW_CONFIDENCE`, `MISSING_CLAIM_OBSERVED`, `CV_EVIDENCE_UNAVAILABLE`.
`provider_issues` non-empty ⇒ "evidence unavailable — needs review" (not a product mismatch). `suggestion_issues` non-empty ⇒ show nothing for suggestions; the assessment is still valid.
Offsets/length note: titles are Python strings; if you slice titles by index, emoji/accents are code points (JS UTF-16 differs) — use `proposed_text` as given.

```python
import requests
BASE = "http://127.0.0.1:8000"
r = requests.post(f"{BASE}/assess", json=payload, headers={"X-Request-ID": "ui-1"}, timeout=15)
b = r.json()
if r.status_code != 200: st.error(f"{b['error']['code']} (request {b['error']['request_id']})")
else:
    if b["mode"] == "STUB": st.warning(b["banner"])
    for fix, view in zip(b["suggested_fixes"], b["suggestion_views"]):
        (show_replacement if view["kind"] == "REPLACEMENT" else show_note)(fix)
d = requests.post(f"{BASE}/listings/{lid}/decisions", json=decision)
if d.status_code == 501: st.info("Decision checked but NOT saved (persistence not available yet)")
```

## 1. Color mismatch with a proposed replacement (scenario X) — request `examples/api/assess_request.json`
```json
{
  "mode": "STUB",
  "banner": "STUB / DEMO MODE - output is deterministic fixture data, NOT from trained or evaluated models.",
  "contract_version": "1.0.0-draft",
  "review_policy_status": "PROPOSED",
  "listing_id": "DEMO-LST-002",
  "evidence_flags": [],
  "provider_issues": [],
  "suggested_fixes": [
    {
      "suggestion_id": "SUG-d3285651794547e71938",
      "listing_id": "DEMO-LST-002",
      "field": "COLOR",
      "original_text": "DEMO Red Summer Dress",
      "proposed_text": "DEMO Blue Summer Dress",
      "reason_code": "COLOR_CONFLICT",
      "template_id": "COLOR_CONFLICT_REPLACE_V1",
      "status": "PROPOSED"
    }
  ],
  "suggestion_views": [
    {
      "suggestion_id": "SUG-d3285651794547e71938",
      "field": "COLOR",
      "kind": "REPLACEMENT",
      "template_id": "COLOR_CONFLICT_REPLACE_V1",
      "template_version": "1",
      "reason_code": "COLOR_CONFLICT",
      "status": "PROPOSED",
      "requires_seller_decision": true,
      "explanation": "Proposed title with the colour word replaced by the colour suggested by the image evidence. A proposal for human review, not a verified fact."
    }
  ],
  "suggestion_skipped": [],
  "suggestion_issues": [],
  "suggestion_policy": {
    "config_id": "SUGGEST-INTERIM-0",
    "status": "PROPOSED",
    "min_confidence": 0.7,
    "allow_type_replacement": false,
    "suggest_missing_attribute": false,
    "blocking_image_flags": [
      "BLURRY",
      "LOW_BRIGHTNESS",
      "LOW_RESOLUTION"
    ]
  },
  "storage": {
    "kind": "InMemoryStubRepository",
    "durable": false
  },
  "assessment": {
    "overall_severity": "MAJOR",
    "inconsistency_level": "SINGLE_ATTRIBUTE",
    "review_state": "NEEDS_REVIEW",
    "evidence_flags": [],
    "assessed_at": "2026-11-19T10:01:00Z",
    "mode": "STUB"
  },
  "execution": {
    "request_id": "demo-req-0001",
    "duration_ms": 0.0,
    "steps": [
      "validate_input:OK",
      "cv:OK",
      "nlp:OK",
      "mismatch:OK",
      "policy:OK",
      "suggestions:OK"
    ]
  },
  "provider_status": {
    "cv": "OK",
    "nlp": "OK",
    "mismatch": "OK"
  },
  "policy": {
    "policy_id": "INTERIM-PROPOSED-0",
    "policy_status": "PROPOSED",
    "rules_applied": [
      "INV-MISMATCH-NEVER-READY [APPROVED_INVARIANT]",
      "Q-01-SINGLE-MAJOR [UNRESOLVED]"
    ]
  },
  "visual_evidence": "...",
  "text_claims": "...",
  "mismatch_report": "..."
}
```
## 2. Both attributes mismatch (scenario L): REPLACEMENT for color + REVIEW_NOTE for type
```json
{
  "mode": "STUB",
  "banner": "STUB / DEMO MODE - output is deterministic fixture data, NOT from trained or evaluated models.",
  "contract_version": "1.0.0-draft",
  "review_policy_status": "PROPOSED",
  "listing_id": "DEMO-LST-006",
  "evidence_flags": [],
  "provider_issues": [],
  "suggested_fixes": [
    {
      "suggestion_id": "SUG-216253889337c8cb5998",
      "listing_id": "DEMO-LST-006",
      "field": "COLOR",
      "original_text": "DEMO Red Canvas Sneakers",
      "proposed_text": "DEMO Blue Canvas Sneakers",
      "reason_code": "COLOR_CONFLICT",
      "template_id": "COLOR_CONFLICT_REPLACE_V1",
      "status": "PROPOSED"
    },
    {
      "suggestion_id": "SUG-dc8a1d6c1136412749c2",
      "listing_id": "DEMO-LST-006",
      "field": "PRODUCT_TYPE",
      "original_text": "DEMO Red Canvas Sneakers",
      "proposed_text": "Review: the title says product type 'sneakers', but the image evidence suggests 'dress'. Please verify the product type.",
      "reason_code": "TYPE_CONFLICT",
      "template_id": "TYPE_CONFLICT_REVIEW_V1",
      "status": "PROPOSED"
    }
  ],
  "suggestion_views": [
    {
      "suggestion_id": "SUG-216253889337c8cb5998",
      "field": "COLOR",
      "kind": "REPLACEMENT",
      "template_id": "COLOR_CONFLICT_REPLACE_V1",
      "template_version": "1",
      "reason_code": "COLOR_CONFLICT",
      "status": "PROPOSED",
      "requires_seller_decision": true,
      "explanation": "Proposed title with the colour word replaced by the colour suggested by the image evidence. A proposal for human review, not a verified fact."
    },
    {
      "suggestion_id": "SUG-dc8a1d6c1136412749c2",
      "field": "PRODUCT_TYPE",
      "kind": "REVIEW_NOTE",
      "template_id": "TYPE_CONFLICT_REVIEW_V1",
      "template_version": "1",
      "reason_code": "TYPE_CONFLICT",
      "status": "PROPOSED",
      "requires_seller_decision": true,
      "explanation": "Review note: the title product type and the image evidence disagree."
    }
  ],
  "suggestion_skipped": [
    {
      "field": "PRODUCT_TYPE",
      "code": "REPLACEMENT_POLICY_DISABLED",
      "detail": "title replacement for this attribute is disabled by default; review note proposed"
    }
  ],
  "suggestion_issues": [],
  "suggestion_policy": {
    "config_id": "SUGGEST-INTERIM-0",
    "status": "PROPOSED",
    "min_confidence": 0.7,
    "allow_type_replacement": false,
    "suggest_missing_attribute": false,
    "blocking_image_flags": [
      "BLURRY",
      "LOW_BRIGHTNESS",
      "LOW_RESOLUTION"
    ]
  },
  "storage": {
    "kind": "InMemoryStubRepository",
    "durable": false
  },
  "assessment": {
    "overall_severity": "MAJOR",
    "inconsistency_level": "MULTI_ATTRIBUTE",
    "review_state": "NEEDS_REVIEW",
    "evidence_flags": [],
    "assessed_at": "2026-11-19T10:02:00Z",
    "mode": "STUB"
  },
  "execution": {
    "request_id": "demo-req-0001",
    "duration_ms": 0.0,
    "steps": [
      "validate_input:OK",
      "cv:OK",
      "nlp:OK",
      "mismatch:OK",
      "policy:OK",
      "suggestions:OK"
    ]
  },
  "provider_status": {
    "cv": "OK",
    "nlp": "OK",
    "mismatch": "OK"
  },
  "policy": {
    "policy_id": "INTERIM-PROPOSED-0",
    "policy_status": "PROPOSED",
    "rules_applied": [
      "INV-MISMATCH-NEVER-READY [APPROVED_INVARIANT]",
      "Q-02-MULTIPLE-MAJOR [UNRESOLVED]"
    ]
  },
  "visual_evidence": "...",
  "text_claims": "...",
  "mismatch_report": "..."
}
```
## 3. Type mismatch → review note only (scenario R)
```json
{
  "suggested_fixes": [
    {
      "suggestion_id": "SUG-35e9df7299a19d7a424a",
      "listing_id": "DEMO-LST-012",
      "field": "PRODUCT_TYPE",
      "original_text": "DEMO Black Shirt",
      "proposed_text": "Review: the title says product type 'shirt', but the image evidence suggests 'jacket'. Please verify the product type.",
      "reason_code": "TYPE_CONFLICT",
      "template_id": "TYPE_CONFLICT_REVIEW_V1",
      "status": "PROPOSED"
    }
  ],
  "suggestion_views": [
    {
      "suggestion_id": "SUG-35e9df7299a19d7a424a",
      "field": "PRODUCT_TYPE",
      "kind": "REVIEW_NOTE",
      "template_id": "TYPE_CONFLICT_REVIEW_V1",
      "template_version": "1",
      "reason_code": "TYPE_CONFLICT",
      "status": "PROPOSED",
      "requires_seller_decision": true,
      "explanation": "Review note: the title product type and the image evidence disagree."
    }
  ],
  "suggestion_skipped": [
    {
      "field": "PRODUCT_TYPE",
      "code": "REPLACEMENT_POLICY_DISABLED",
      "detail": "title replacement for this attribute is disabled by default; review note proposed"
    }
  ]
}
```
## 4. Low-confidence mismatch → no suggestion (scenario T)
```json
{
  "suggested_fixes": [],
  "suggestion_views": [],
  "suggestion_skipped": [
    {
      "field": "COLOR",
      "code": "LOW_CONFIDENCE",
      "detail": "confidence below the PROVISIONAL threshold 0.7 or flagged low-confidence"
    }
  ],
  "review_state": "NEEDS_REVIEW"
}
```
## 5. Missing color observed, no suggestion (scenario S)
```json
{
  "suggested_fixes": [],
  "suggestion_skipped": [
    {
      "field": "COLOR",
      "code": "MISSING_CLAIM_OBSERVED",
      "detail": "the title states no value for this attribute (not treated as an error); missing-attribute suggestions are disabled (business rule OPEN)"
    }
  ],
  "review_state": "READY"
}
```
## 6. CV unavailable → no image-based suggestion (scenario I), HTTP 200, never READY
```json
{
  "suggested_fixes": [],
  "provider_issues": [
    {
      "provider": "CV",
      "code": "CV_PROVIDER_UNAVAILABLE",
      "message": "CV provider failed to produce output"
    }
  ],
  "suggestion_skipped": [
    {
      "field": "COLOR",
      "code": "FINDING_NOT_ACTIONABLE",
      "detail": "finding undetermined (PROVIDER_FAILURE)"
    },
    {
      "field": "PRODUCT_TYPE",
      "code": "FINDING_NOT_ACTIONABLE",
      "detail": "finding undetermined (PROVIDER_FAILURE)"
    }
  ],
  "review_state": "NEEDS_REVIEW"
}
```
## 7. Arabic title replacement (scenario U) / multiple occurrences → review note (scenario W)
```json
{
  "arabic": [
    [
      "فستان أحمر صيفي",
      "فستان أزرق صيفي"
    ]
  ],
  "multiple_occurrences": [
    [
      "COLOR_CONFLICT_REVIEW_V1",
      "REVIEW_NOTE"
    ]
  ],
  "multiple_occurrences_skipped": [
    {
      "field": "COLOR",
      "code": "AMBIGUOUS_SOURCE_SPANS",
      "detail": "several occurrences of this attribute; not replacing blindly; review note proposed instead"
    }
  ]
}
```
## 8. Review queue preview (priority order) — `GET /review-queue?sort=priority&limit=3`
```json
{
  "mode": "STUB",
  "queue_status": "STUB_NON_DURABLE_DEMO",
  "note": "Demonstration view over the in-memory stub store; not the final persistent review queue.",
  "review_policy_status": "PROPOSED",
  "state_filter": null,
  "total": 3,
  "total_matching": 7,
  "limit": 3,
  "offset": 0,
  "sort": "priority",
  "has_more": true,
  "scan_truncated": false,
  "storage": {
    "kind": "InMemoryStubRepository",
    "durable": false
  },
  "items": [
    {
      "listing_id": "DEMO-LST-002",
      "review_state": "NEEDS_REVIEW",
      "overall_severity": "MAJOR",
      "suggestion_views": [
        [
          "COLOR",
          "REPLACEMENT"
        ]
      ]
    },
    {
      "listing_id": "DEMO-LST-006",
      "review_state": "NEEDS_REVIEW",
      "overall_severity": "MAJOR",
      "suggestion_views": [
        [
          "COLOR",
          "REPLACEMENT"
        ],
        [
          "PRODUCT_TYPE",
          "REVIEW_NOTE"
        ]
      ]
    },
    {
      "listing_id": "DEMO-LST-012",
      "review_state": "NEEDS_REVIEW",
      "overall_severity": "MAJOR",
      "suggestion_views": [
        [
          "PRODUCT_TYPE",
          "REVIEW_NOTE"
        ]
      ]
    }
  ]
}
```
## 9. Stored stub listing — `GET /listings/DEMO-LST-002` (non-durable)
```json
{
  "storage": {
    "kind": "InMemoryStubRepository",
    "durable": false
  },
  "mode": "STUB",
  "suggested_fixes": [
    {
      "suggestion_id": "SUG-d3285651794547e71938",
      "listing_id": "DEMO-LST-002",
      "field": "COLOR",
      "original_text": "DEMO Red Summer Dress",
      "proposed_text": "DEMO Blue Summer Dress",
      "reason_code": "COLOR_CONFLICT",
      "template_id": "COLOR_CONFLICT_REPLACE_V1",
      "status": "PROPOSED"
    }
  ],
  "suggestion_views": [
    {
      "suggestion_id": "SUG-d3285651794547e71938",
      "field": "COLOR",
      "kind": "REPLACEMENT",
      "template_id": "COLOR_CONFLICT_REPLACE_V1",
      "template_version": "1",
      "reason_code": "COLOR_CONFLICT",
      "status": "PROPOSED",
      "requires_seller_decision": true,
      "explanation": "Proposed title with the colour word replaced by the colour suggested by the image evidence. A proposal for human review, not a verified fact."
    }
  ]
}
```
## 10. Seller decision — valid but not persisted (HTTP 501)
```json
{
  "error": {
    "code": "PERSISTENCE_NOT_IMPLEMENTED",
    "message": "Seller decision persistence is not implemented yet; nothing was saved.",
    "details": [
      {
        "decision_valid": true,
        "persisted": false,
        "published": false,
        "replay": false,
        "suggestion_id": "SUG-d3285651794547e71938",
        "would_set_suggestion_status": "ACCEPTED"
      }
    ],
    "planned_for": "2026-11-27 (M4 route + M2 SQLite repository)",
    "request_id": "demo-req-0001"
  }
}
```
Unknown suggestion (HTTP 404): `SUGGESTION_NOT_FOUND` · EDIT without text (HTTP 422): `INVALID_SELLER_DECISION` · already decided: HTTP 409 `SUGGESTION_ALREADY_DECIDED` (once persistence exists).
## 11. Agree listing (scenario O): no suggestions, READY (provisional)
`suggested_fixes: []`, `review_state: READY`.
## 12. Health
```json
{
  "status": "ok",
  "service": "smartlisting-copilot-backend",
  "contract_version": "1.0.0-draft",
  "contract_status": "DRAFT (not frozen / not approved)",
  "mode": "STUB",
  "banner": "STUB / DEMO MODE - output is deterministic fixture data, NOT from trained or evaluated models.",
  "providers": {
    "cv": {
      "name": "mock_cv",
      "mode": "STUB",
      "is_stub": true,
      "available": true
    },
    "nlp": {
      "name": "mock_nlp",
      "mode": "STUB",
      "is_stub": true,
      "available": true
    },
    "mismatch": {
      "name": "mock_mismatch",
      "mode": "STUB",
      "is_stub": true,
      "available": true
    }
  },
  "storage": {
    "kind": "InMemoryStubRepository",
    "durable": false
  },
  "application_status": "ok",
  "provider_readiness": {
    "cv": "STUB_READY",
    "nlp": "STUB_READY",
    "mismatch": "STUB_READY"
  },
  "real_integrations": {
    "cv": "NOT_INTEGRATED",
    "nlp": "NOT_INTEGRATED",
    "mismatch": "NOT_INTEGRATED",
    "database": "NOT_INTEGRATED"
  },
  "checks_performed": [
    "application process responding",
    "providers registered",
    "provider modes read from metadata"
  ],
  "not_checked": [
    "database connectivity",
    "model weights / inference",
    "image storage"
  ]
}
```
## Error codes
`INVALID_LISTING_INPUT`, `INVALID_SELLER_DECISION`, `INVALID_QUEUE_FILTER`, `LISTING_NOT_FOUND`(404), `SUGGESTION_NOT_FOUND`(404), `SUGGESTION_ALREADY_DECIDED`(409), `PERSISTENCE_NOT_IMPLEMENTED`(501), `STORAGE_UNAVAILABLE`(503), `INTERNAL_ERROR`(500). `*_PROVIDER_*` / `SUGGESTION_GENERATION_FAILED` appear inside the 200 body, not as HTTP errors.
