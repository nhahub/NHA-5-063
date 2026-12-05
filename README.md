<div align="center">

# 🛍️ SmartListing Copilot
### Multimodal AI for Fashion E-Commerce Listing Quality Control
**Detect inconsistencies. Explain the evidence. Correct with confidence.**

**Digital Egypt Pioneers Initiative (DEPI) · Microsoft Machine Learning**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-Vision-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST_API-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Seller_UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Persistence-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Optional_AI-222222?style=for-the-badge)

![Scope](https://img.shields.io/badge/Scope-Type_%26_Color-0F766E)
![Workflow](https://img.shields.io/badge/Workflow-Human_in_the_loop-0F766E)
![Release](https://img.shields.io/badge/Release-Submission_Candidate-blue)

[Overview](#overview) · [Architecture](#system-architecture) · [Evaluation](#evaluation) · [Quick start](#quick-start) · [API](#api-reference) · [Documentation](#documentation)

</div>

---

## Overview

Inconsistent product photos and titles can undermine search relevance, customer trust and catalog quality. SmartListing Copilot is an evidence-driven decision-support application that compares product images with seller titles, identifies type and color conflicts, and guides sellers through controlled correction and reassessment.

| Detect | Explain | Correct | Verify |
|---|---|---|---|
| Compare independent visual and textual evidence | Explain conflicts and uncertainty | Offer policy-approved corrections | Reassess saved changes and retain history |

The seller remains in control. Nothing is automatically published.

## Core capabilities

- Dual-head MobileNetV3-Small visual classification and catalog-aware rule-based title NLP.
- Confidence-aware mismatch detection, abstention and provider failure handling.
- Cross-attribute correction safeguards and persistent review decisions.
- Linked reassessment, resolution history, dashboard and HTML/JSON reports.
- Arabic and English title support; bilingual RTL/LTR interface in the bilingual update. Mixed-language extraction remains limited.
- Bounded Ask Copilot assistant with optional local Qwen intent routing and deterministic fallback.
- Optional CLIP, adaptive TTA, foreground hints and advisory color fusion.
- Frozen checkpoints, evaluation artifacts, regression tests and integrity manifests.

## System architecture

```mermaid
flowchart TB
    U[Seller / Reviewer] --> UI[Streamlit UI]
    UI --> API[FastAPI REST API]
    API --> ORCH[Assessment orchestrator]
    ORCH --> IMG[Image validation and preprocessing]
    ORCH --> NLP[Catalog-aware title NLP]
    IMG --> CNN[MobileNetV3 dual-head inference]
    IMG -. Optional .-> ADV[CLIP / TTA / advisory fusion]
    CNN --> POL[Deterministic mismatch and quality policy]
    NLP --> POL
    POL --> CORR[Cross-attribute correction engine]
    CORR --> DB[(SQLite assessments and decisions)]
    CORR --> API
    ADV -. Advisory evidence .-> API
    API --> UI
    UI --> CHAT[Bounded conversational Copilot]
    CHAT --> KB[Local seller policy cards]
    CHAT -. Optional routing .-> LLM[Ollama / Qwen]
    KB --> VALID[Validated read-only response]
    LLM --> VALID
    CHAT --> VALID
    VALID --> UI
    UI -->|Explicit seller decision| API
    API -->|Linked reassessment| DB
    DB --> API
    classDef core fill:#0f766e,color:#fff,stroke:#115e59
    classDef optional fill:#e0f2fe,color:#0c4a6e,stroke:#0284c7,stroke-dasharray:5 5
    class ORCH,POL,CORR,VALID core
    class ADV,LLM optional
```

Optional readers and the LLM cannot override confirmed findings, change thresholds, write seller decisions or authorize publication. Core assessment works without them.

### Multimodal pipeline

```mermaid
flowchart LR
    A[Photo] --> B[Quality gates] --> C[Visual attributes]
    D[Seller title] --> E[Title parser] --> F[Canonical claims]
    C --> G[Compare evidence]
    F --> G
    G --> H{Sufficient evidence?}
    H -->|No| I[Undetermined / review]
    H -->|Yes| J{Attributes agree?}
    J -->|Yes| K[Match]
    J -->|No| L[Mismatch]
    L --> M[Cross-attribute validation] --> N[Safe suggestion or manual review]
```

The description is stored for context, not used as an additional extraction input. Seller-selected category is checked separately and is not visual ground truth.

| Layer | Implementation |
|---|---|
| CV | Transfer learning, MobileNetV3-Small, 128 × 128 input, type and color heads |
| NLP | Catalog-aware lexicons, normalization, regex, canonical mapping and source spans |
| Policy | Frozen CV acceptance thresholds: type 0.30, color 0.60; default mismatch comparison threshold 0.70. These serve different purposes; end-to-end threshold approval remains pending. |
| Advisory vision | CLIP ViT-B/32, TTA and category-aware fusion; CNN and TTA are not independent votes |
| Copilot | Tagged local policy retrieval, optional Qwen3 4B Instruct or Qwen2.5 1.5B routing, validated response assembly |

### Bounded conversational assistant

```mermaid
flowchart LR
    V[Assessment evidence] --> R[Retrieve approved guidance]
    Q[Seller question] --> R
    R --> L[Optional local Qwen intent planner]
    L --> A[Validate plan and read assessment]
    R -. Deterministic fallback .-> A
    A --> O[Grounded seller response]
```

Invalid plans, timeouts and unavailable models fall back to deterministic guidance. This is a bounded multi-role workflow, not six independent LLM agents, unrestricted generation or vector-database RAG. Recent conversation context is bounded per listing in the browser session.

## Human-in-the-loop review lifecycle

```mermaid
stateDiagram-v2
    [*] --> Assessed
    Assessed --> Ready: sufficient matching evidence
    Assessed --> AwaitingReview: conflict or uncertainty
    AwaitingReview --> AwaitingReview: accept/edit/ignore recorded
    AwaitingReview --> Reassessment: explicitly recheck saved title
    Reassessment --> Resolved: READY and both attributes MATCH
    Reassessment --> AwaitingReview: incomplete or failed recheck
    Resolved --> ReviewHistory: retain linked records
```

SQLite migration `0002` links the original assessment, seller decision and reassessment. Acceptance alone does not resolve a review: resolution also requires no failure flag and matching processing mode. Resolved records remain in history.

| Photo | Title | Expected behavior if evidence is sufficient |
|---|---|---|
| Black T-shirt | Men's Red Casual T-Shirt | Color conflict; suggest black if type agrees |
| Yellow dress | Women's Black Running Shoes | Type and color conflict; manual review |
| White sneakers | Women's White Casual Sneakers | Ready if both attributes match |
| Ambiguous image | Any title | Explain uncertainty; avoid unsupported correction |

These are illustrative scenarios, not measured success rates.

### Consistency indicator

Each attribute contributes 50 points. For confirmed matches `M` and unresolved attributes `U`, the consistency interval is `50 × M` to `50 × (M + U)`.

| Evidence | Indicator |
|---|---|
| Both match | 100/100 |
| One match, one conflict | 50/100 |
| Both conflict | 0/100 |
| One match, one unresolved | 50–100/100 |
| Both unresolved | Insufficient evidence |

This measures type/color consistency only, not overall listing quality or model accuracy.

## Dataset and supported scope

Fashion Product Images Small, with canonical label normalization and split-integrity controls.

| Dataset stage | Images |
|---|---:|
| Original | 44,419 |
| Cleaned | 43,670 |
| Train | 30,743 |
| Validation | 6,467 |
| Test | 6,460 |

**5 product groups:** Apparel, Footwear, Accessories, Personal Care, Other.

**13 color families:** Black, White, Grey/Silver, Blue, Brown, Beige/Nude, Red, Pink, Purple, Green, Yellow, Orange, Gold.

Raw images are not required for inference. Dataset and model redistribution remain subject to their respective terms.

## Evaluation

### Frozen CV held-out evaluation — 29 November 2026

[Recorded M3 evidence](03-Implementation/backend/evidence/m3_cv/evaluation_summary.md). Type: 6,460 test rows; color: 6,410 (50 neutral labels excluded).

| Metric | Product type | Color |
|---|---:|---:|
| Closed-set accuracy | 98.72% | 72.12% |
| Macro-F1 | 83.19% | 66.61% |
| Coverage at frozen threshold | 100% | 70.55% |
| Selective accuracy | 98.72% | 84.41% |
| Strict accuracy | 98.72% | 59.55% |
| CLIP zero-shot macro-F1 | 73.92% | 56.97% |

Selective accuracy considers retained predictions only. Strict accuracy counts abstentions as not correct. Macro-F1 exposes class imbalance; the rare Other class achieved 3/16 correct (F1 21.43%). These are CV metrics, not end-to-end or assistant accuracy.

<div align="center">
<table><tr><td align="center"><strong>Product-type confusion matrix</strong><br><img src="03-Implementation/backend/evidence/m3_cv/confusion_matrix_type.png" width="390" alt="Product-type confusion matrix"></td><td align="center"><strong>Color confusion matrix</strong><br><img src="03-Implementation/backend/evidence/m3_cv/confusion_matrix_colour.png" width="390" alt="Color confusion matrix"></td></tr></table>
</div>

### NLP diagnostic evaluation — 4 December 2026

88 English titles, 155 eligible attribute claims, 21 held claims. AI-assisted reference annotations; not independently human-validated.

| Metric | Product type | Color |
|---|---:|---:|
| Eligible claims | 83 | 72 |
| Exact claim accuracy | 72.29% | 100% |
| Precision | 98.36% | 100% |
| Recall | 72.29% | 100% |
| F1 | 83.33% | 100% |
| Coverage | 73.49% | 100% |

Combined exact claim accuracy: **132/155 (85.16%)**. Color includes 56 present and 16 absent claims. Type errors include 22 undetermined and one incorrect classification. Vocabulary gaps and mixed-language handling remain limitations. These English results do not establish Arabic performance.

Historical synthetic rule verification recorded 12,219 attribute-level checks with zero errors across 8,730 synthetic fixtures. Synthetic checks are not independent real-world accuracy.

### End-to-end mismatch diagnostics — 4 December 2026

60 real assessments, with attribute-specific eligibility masks. Repeated development diagnostic, not a fresh independent holdout. Current diagnostic version: `e2e-84cca9abafd42606`.

| Metric | Type | Color | Any listing mismatch |
|---|---:|---:|---:|
| Eligible cases | 52 | 29 | 29 |
| Coverage | 92.31% | 62.07% | 75.86% |
| Covered accuracy | 95.83% | 100% | 95.45% |
| Strict accuracy | 88.46% | 62.07% | 72.41% |
| Strict recall | 91.67% | 66.67% | 93.75% |
| Strict F1 | 91.67% | 80.00% | 93.75% |

Overall mismatch precision: **93.75%** (15 true positives, one false positive among determined predictions; one actual mismatch was undetermined). Strict recall accounts for that abstention. The overall listing result is not the F1 of each attribute.

**Evaluation status:** provisional diagnostic evidence; independent QA and end-to-end threshold approval remain pending. Later local diagnostic outputs are not asserted to be packaged in the repository.

### Optional vision research

Historical low-confidence validation comparison (1,249 cases): CNN 50.04%, CLIP 44.44%, advisory fusion 53.08%. Exploratory, not independent validation or proof of improved held-out accuracy. [Research evidence](03-Implementation/backend/evidence/experimental_vision/advisory_fusion_validation.json).

## Testing and reproducibility

| Verification | Recorded result | Scope |
|---|---:|---|
| Backend regression | 807/807 | Packaged release |
| Backend + QA regression | 884/884 | Later local run |
| Correction-related selection | 274/274 | Subset of 884; not additive |
| Frontend logic | 121/121 | Packaged release |
| Localization tests | 13/13 | Bilingual update |
| Real assessments | 60/60 | Later local diagnostic |
| SQLite reopen checks | 60/60 | Later local diagnostic |
| Original bundle integrity | 777/777 | Original manifest |
| Bilingual bundle integrity | 781/781 | Updated bundle manifest |

Recorded runs, not live CI status. Browser acceptance and optional-model execution are separate checks. No claim of production readiness or independent final QA is made.

## Technology stack

| Layer | Technologies |
|---|---|
| Language | Python 3.11 |
| Presentation | Streamlit, HTTPX, Pillow |
| API | FastAPI, Pydantic, Uvicorn |
| Vision | PyTorch, Torchvision, MobileNetV3 |
| Optional AI | Transformers, CLIP, TTA, Ollama, Qwen |
| Persistence | SQLite, versioned SQL migrations |
| Evaluation | NumPy, Pandas, SciPy, scikit-learn, Matplotlib |
| Verification | pytest, smoke scripts, SHA-256 manifests |
| Demo delivery | Local launcher, optional Cloudflare Tunnel |

## Repository structure

```text
NHA-5-063/
├── README.md
├── 01-Project-Documentation/
├── 02-System Design & Analysis/
└── 03-Implementation/
    ├── backend/
    │   ├── app/
    │   ├── cv_artifacts/
    │   ├── m3_cv/
    │   ├── nlp/
    │   ├── data/
    │   ├── evidence/
    │   ├── docs/
    │   ├── qa/
    │   ├── tests/
    │   ├── m3_tests/
    │   └── scripts/
    ├── frontend/
    │   ├── app.py
    │   ├── smartlisting_ui/
    │   └── tests/
    ├── run_live_demo.py
    ├── verify_bundle.py
    ├── BUNDLE_SHA256SUMS.txt
    ├── FINAL_RELEASE.md
    └── REVIEW_LIFECYCLE_UPDATE.md
```

## Quick start

Windows PowerShell, Python 3.11 and Git. CPU inference is supported; no retraining required.

```powershell
git clone https://github.com/nhahub/NHA-5-063.git
cd NHA-5-063/03-Implementation
py -3.11 verify_bundle.py
```

The expected hash count depends on the checked-out bundle version. The root README is outside the implementation manifest. The bilingual update was published separately on [feature/bilingual-ui](https://github.com/nhahub/NHA-5-063/tree/feature/bilingual-ui); verify its merge status before assuming main includes it.

### Backend

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-cv.txt
.\.venv\Scripts\python.exe scripts\verify_release_hashes.py
cd ..
```

### Frontend and launch

```powershell
cd frontend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..
py -3.11 run_live_demo.py --no-llm --no-clip
```

| Service | URL |
|---|---|
| Seller UI | http://127.0.0.1:8502 |
| Swagger | http://127.0.0.1:8001/docs |
| Health | http://127.0.0.1:8001/health |

Ctrl+C stops both services. Each launcher invocation creates an isolated database and upload directory. Preserve configured paths for persistence across launches.

### Optional enhanced AI mode

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-clip-experimental.txt
.\.venv\Scripts\python.exe scripts\download_experimental_clip.py
cd ..
ollama pull qwen3:4b-instruct
py -3.11 run_live_demo.py
```

Install and start Ollama separately. Stop the previous launcher before switching modes. Lightweight alternative: pull `qwen2.5:1.5b` and launch with `--llm-model qwen2.5:1.5b`. Use `--technical` only for local diagnostics; it is not an access-control boundary.

### Run tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests qa/evaluation m3_tests
cd ../frontend
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest -q
cd ..
```

Optional smoke scripts:

```powershell
.\backend\.venv\Scripts\python.exe smoke_integrated.py
.\backend\.venv\Scripts\python.exe smoke_quality_features.py
.\frontend\.venv\Scripts\python.exe smoke_local_assistant.py
```

A correct fallback response does not prove actual LLM execution.

## API reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Provider and service status |
| POST | `/uploads/images` | Validated image upload |
| POST | `/assess` | Multimodal assessment |
| GET | `/listings/{listing_id}` | Stored listing and assessment |
| GET | `/review-queue` | Prioritized review records |
| GET | `/listings/{listing_id}/decisions` | Decision history |
| POST | `/listings/{listing_id}/decisions` | Record seller decision |
| POST | `/listings/{listing_id}/reassessments` | Linked recheck |
| GET | `/listings/{listing_id}/reassessments/latest` | Latest linked comparison |
| GET | `/quality-analytics` | Aggregate counts |

```mermaid
sequenceDiagram
    actor Seller
    participant UI as Streamlit
    participant API as FastAPI
    participant AI as Assessment engine
    participant DB as SQLite
    Seller->>UI: Submit photo and title
    UI->>API: Upload and assess
    API->>AI: Extract and compare evidence
    AI-->>API: Findings and permitted suggestions
    API->>DB: Store assessment
    API-->>UI: Results
    Seller->>UI: Accept or edit correction
    UI->>API: Save decision
    API->>DB: Preserve decision
    Seller->>UI: Reassess saved title
    UI->>API: Request linked reassessment
    API->>AI: Recheck original photo and saved title
    API->>DB: Store new assessment and link
    API-->>UI: Updated review status
```

## Safety, privacy and limitations

- Human approval and successful reassessment are required for verified resolution.
- Low-confidence or ambiguous evidence can remain undetermined; rare categories and difficult colors are weaker.
- The system checks coarse type and color only, not brand, material, authenticity, exact subtype, price or complete catalog quality.
- English NLP diagnostic results do not establish bilingual generalization. Mixed-language claims can be missed.
- Analytics counts assessments rather than distinct review tickets.
- Local demo is not a production multi-tenant service. Do not expose backend APIs, private images, databases or technical diagnostics publicly. Temporary tunnels are not authentication and should be used only for controlled demonstrations with non-sensitive data.

## Future work

Expand context-aware NLP vocabulary; improve rare-category and color recognition; conduct independent bilingual evaluation; complete human QA and threshold approval; strengthen deployment security and browser acceptance testing.

## Documentation

- [Project documentation](01-Project-Documentation/)
- [System design and analysis](02-System%20Design%20%26%20Analysis/)
- [Release guide](03-Implementation/FINAL_RELEASE.md)
- [Review lifecycle update](03-Implementation/REVIEW_LIFECYCLE_UPDATE.md)
- [CV evaluation evidence](03-Implementation/backend/evidence/m3_cv/)
- [Backend documentation](03-Implementation/backend/docs/)
- [Repository](https://github.com/nhahub/NHA-5-063)

## Team

| Member | Responsibility |
|---|---|
| Samah | Data and dataset preparation |
| Habiba | Computer vision |
| Kenzy | NLP and mismatch detection |
| Hager | Backend, orchestration and demo |
| Hunia | Evaluation and QA |
| Rowan | Team leadership and frontend |

---
<div align="center">

**SmartListing Copilot — Make every listing keep its promise.**

DEPI · Microsoft Machine Learning

</div>
