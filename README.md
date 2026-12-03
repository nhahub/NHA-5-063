<div align="center">

# 🛍️ SmartListing Copilot

### Multimodal AI for Fashion E-Commerce Listing Quality Control

**Detect inconsistencies. Explain the evidence. Correct with confidence.**

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-Computer_Vision-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST_API-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Seller_UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![SQLite](https://img.shields.io/badge/SQLite-Persistence-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Ollama](https://img.shields.io/badge/Ollama-Local_AI-222222?style=for-the-badge)](https://ollama.com/)

![Scope](https://img.shields.io/badge/Scope-Product_Type_%26_Color-0F766E)
![Workflow](https://img.shields.io/badge/Workflow-Human_in_the_loop-0F766E)
![Release](https://img.shields.io/badge/Release-Submission_Candidate-blue)

[Overview](#-overview) · [Architecture](#-system-architecture) · [Evaluation](#-model-evaluation) · [Quick start](#-quick-start) · [API](#-api-reference) · [Documentation](#-documentation)

</div>

---

## 🎯 Overview

Product listings can contain titles that contradict their images, creating confusing catalog entries and manual review overhead. **SmartListing Copilot** is an evidence-driven decision-support application that compares product photos with seller-provided titles, detects attribute conflicts, and guides sellers through safe corrections and reassessment.

The application combines a frozen transfer-learning vision model, catalog-aware NLP, deterministic decision policies, persistent review management and a bounded conversational assistant. The seller retains control over every correction. **No product is automatically published.**

| 🔍 Detect | 💬 Explain | 🛠️ Correct | ✅ Verify |
| :--- | :--- | :--- | :--- |
| Compare visual and textual attributes | Present conflicts and uncertainty | Offer policy-approved suggestions | Reassess saved corrections and preserve history |

## ✨ Core capabilities

| Capability | Implementation |
|---|---|
| Multimodal assessment | Independent image inference and title extraction |
| Visual intelligence | MobileNetV3-Small, dual product-type/color heads |
| Optional visual diagnostics | CLIP, adaptive test-time augmentation (TTA), foreground hints and category-aware advisory fusion |
| Policy engine | Confidence-aware match, mismatch and undetermined findings; provider failures handled separately |
| Safe correction | Cross-attribute validation blocks misleading color-only rewrites when product type is unresolved or contradictory |
| Conversational Copilot | Context-aware questions, local policy retrieval, optional Qwen semantic routing and validated answers |
| Review management | Prioritized queue, explicit seller decisions, persistent linked reassessments and resolved history |
| Quality insights | Type/color consistency indicator, aggregate analytics and HTML/JSON reports |
| Reproducibility | Packaged frozen checkpoint, mappings, evaluation artifacts, regression tests and integrity manifest |

## 🏗 System architecture

```mermaid
flowchart TB
    U[Seller / Reviewer] --> UI[Streamlit seller interface]
    UI --> API[FastAPI REST API]
    API --> ORCH[Assessment orchestrator]
    ORCH --> IMG[Image validation and preprocessing]
    ORCH --> NLP[Catalog-aware title NLP]
    IMG --> CNN[MobileNetV3 dual-head inference]
    IMG -. Optional .-> ADV[CLIP / TTA / advisory color fusion]
    CNN --> POL[Deterministic mismatch and quality policy]
    NLP --> POL
    POL --> CORR[Cross-attribute correction engine]
    CORR --> DB[(SQLite: assessments and decisions)]
    CORR --> API
    ADV -. Advisory evidence .-> API
    API --> UI
    UI --> CHAT[Bounded conversational Copilot]
    CHAT --> KB[Local seller policy cards]
    CHAT -. Optional intent routing .-> LLM[Ollama / Qwen]
    CHAT --> VALID[Validated read-only response assembly]
    KB --> VALID
    LLM --> VALID
    VALID --> UI
    UI -->|Explicit seller decision| API
    API -->|Linked reassessment| DB
    DB --> API
    classDef core fill:#0f766e,color:#fff,stroke:#115e59
    classDef optional fill:#e0f2fe,color:#0c4a6e,stroke:#0284c7,stroke-dasharray:5 5
    classDef storage fill:#ede9fe,color:#4c1d95,stroke:#7c3aed
    class ORCH,POL,CORR,VALID core
    class ADV,LLM optional
    class DB storage
```

**Architectural boundary:** optional visual readers and the LLM do not override confirmed findings, change thresholds, write seller decisions or authorize publication. The core assessment remains operational without them.

### 🔬 Multimodal assessment pipeline

```mermaid
flowchart LR
    A[Photo] --> B[Quality gates]
    B --> C[Visual attributes]
    D[Seller title] --> E[Title parser and taxonomy]
    E --> F[Canonical text claims]
    C --> G[Compare evidence]
    F --> G
    G --> H{Evidence sufficient?}
    H -->|No| I[Undetermined / review]
    H -->|Yes| J{Attributes agree?}
    J -->|Yes| K[Match]
    J -->|No| L[Mismatch]
    L --> M[Cross-attribute validation]
    M --> N[Safe suggestion or manual review]
```

The submitted description is stored for context but is **not** an additional attribute-extraction input. Seller-selected category is checked separately and is not treated as visual ground truth.

### 🧠 Vision and language layers

- **Computer vision:** transfer learning with MobileNetV3-Small and two classification heads. Frozen model acceptance thresholds are 0.30 for type and 0.60 for color; default mismatch comparison thresholds are 0.70. These thresholds serve different purposes.
- **NLP:** catalog-aware title parsing, normalization and canonical taxonomy mapping. The core comparison is not performed by a generative LLM.
- **Advisory vision:** optional CLIP ViT-B/32 zero-shot reading, TTA and category-aware fusion provide tentative visual candidates. CNN and TTA share a model and are not independent votes. Agreement is not a calibrated guarantee.
- **Policy:** compare supported evidence, apply uncertainty rules and construct controlled corrections. A failed provider is not evidence of a product mismatch.

### 🤖 Conversational Copilot — bounded orchestration

```mermaid
flowchart LR
    V[Vision evidence] --> P[Quality and policy]
    T[Language evidence] --> P
    P --> R[Retrieve approved guidance]
    Q[Seller question] --> R
    R --> L[Optional local Qwen intent planner]
    L --> A[Validate plan and read assessment]
    R -. Deterministic fallback .-> A
    A --> O[Grounded seller response]
```

The assistant retrieves tagged local policy cards and optionally uses Qwen3 4B Instruct to select a constrained intent and approved card. Qwen2.5 1.5B is a lightweight supported alternative. Invalid plans, unavailable models and timeouts fall back to deterministic guidance. Responses are assembled from actual assessment data and approved policy; this is a multi-role workflow, **not six independent LLM agents, unrestricted text generation or a vector-database RAG service**. Conversation context is bounded to recent per-listing turns in the browser session.

## 🔄 Human-in-the-loop review lifecycle

```mermaid
stateDiagram-v2
    [*] --> Assessed
    Assessed --> Ready: sufficient matching evidence
    Assessed --> AwaitingReview: conflict or uncertainty
    AwaitingReview --> AwaitingReview: accept or edit saved
    AwaitingReview --> AwaitingReview: ignore recorded
    AwaitingReview --> Reassessment: explicitly recheck saved title
    Reassessment --> Resolved: READY and both attributes MATCH
    Reassessment --> AwaitingReview: incomplete or failed recheck
    Resolved --> ReviewHistory: retain original and corrected records
```

SQLite migration `0002` persists the link between the original assessment, seller decision and new reassessment. Accepting a correction alone does not resolve a review. Successful resolution also requires no failure flag and matching processing mode. Resolved entries leave the awaiting-review filter but remain accessible through resolved and historical views. Original listings are preserved.

### Example scenarios

| Photo | Submitted title | Expected policy behavior when evidence is sufficient |
|---|---|---|
| Black T-shirt | Men's Red Casual T-Shirt | Color conflict; offer black title if type agrees; recheck after acceptance |
| Yellow dress | Women's Black Running Shoes | Type and color conflict; manual review, not a yellow-shoes rewrite |
| White sneakers | Women's White Casual Sneakers | Ready when both attributes agree |
| Ambiguous color | Any title | Explain uncertainty; avoid unsupported automatic correction |

These are demonstration scenarios, not aggregate accuracy claims.

### 📊 Consistency indicator

Each of the two evaluated attributes contributes 50 points. For `M` confirmed matches and `U` unresolved attributes:

`lower = 50 × M` · `upper = 50 × (M + U)`

| Evidence | Display |
|---|---:|
| Both match | 100/100 |
| One match, one conflict | 50/100 |
| Both conflict | 0/100 |
| One match, one unresolved | 50–100/100 |
| Both unresolved | Insufficient evidence |

The indicator measures **type/color consistency only**, not model accuracy, overall catalog quality or publishing approval.

## 📦 Supported scope

**Five canonical product groups:** Apparel · Footwear · Accessories · Personal Care · Other.

**Thirteen color families:** Black · White · Grey/Silver · Blue · Brown · Beige/Nude · Red · Pink · Purple · Green · Yellow · Orange · Gold.

The source dataset is the Fashion Product Images Small dataset with canonical label normalization and split-integrity controls. The full raw image dataset is not required for inference. Dataset and third-party model redistribution remain subject to their respective terms.

## 📈 Model evaluation

Recorded frozen-model held-out evaluation, 29 November 2026, from [M3 evaluation evidence](03-Implementation/backend/evidence/m3_cv/evaluation_summary.md). Type test set: 6,460 rows. Color evaluation: 6,410 rows (50 neutral labels excluded).

| Metric | Product type | Color |
|---|---:|---:|
| Closed-set accuracy | 98.72% | 72.12% |
| Macro-F1 | 83.19% | 66.61% |
| Coverage at frozen model threshold | 100% | 70.5% |
| Selective accuracy | 98.72% | 84.41% |
| Strict accuracy (abstentions not correct) | 98.72% | 59.55% |

<div align="center">
<table><tr><td align="center"><strong>Product-type confusion matrix</strong><br><img src="03-Implementation/backend/evidence/m3_cv/confusion_matrix_type.png" width="390" alt="Product-type confusion matrix"></td><td align="center"><strong>Color confusion matrix</strong><br><img src="03-Implementation/backend/evidence/m3_cv/confusion_matrix_colour.png" width="390" alt="Color confusion matrix"></td></tr></table>
</div>

Selective accuracy is computed only for predictions retained at the stated threshold; coverage is the retained fraction. Macro-F1 highlights performance across classes rather than only frequent labels. These are **CV metrics**, not end-to-end mismatch accuracy or chatbot accuracy.

### Optional vision research

On a historical low-confidence validation comparison fold of 1,249 cases, CNN candidate accuracy was 50.04%, CLIP 44.44%, and category-aware CNN/CLIP fusion 53.08%. This exploratory result is not independent validation, does not establish improved test accuracy and does not change confirmed decision coverage. See [advisory research evidence](03-Implementation/backend/evidence/experimental_vision/advisory_fusion_validation.json).

## 🧰 Technology stack

| Layer | Technologies |
|---|---|
| Language | Python 3.11 |
| Presentation | Streamlit, HTTPX, Pillow |
| API and schemas | FastAPI, Pydantic, Uvicorn |
| Vision | PyTorch, Torchvision, MobileNetV3 |
| Optional vision | Transformers, CLIP, TTA |
| Optional local assistant | Ollama, Qwen, tagged policy retrieval |
| Persistence | SQLite, versioned SQL migrations |
| Data and evaluation | NumPy, Pandas, SciPy, scikit-learn, Matplotlib |
| Verification | pytest, integration smoke scripts, SHA-256 manifests |

## 🗂 Repository structure

```text
NHA-5-063/
├── README.md                         # Repository overview
├── 01-Project-Documentation/          # Project documentation
├── 02-System Design & Analysis/       # Analysis and design deliverables
└── 03-Implementation/
    ├── backend/
    │   ├── app/                      # API, providers, policy and persistence
    │   ├── cv_artifacts/             # Frozen model artifacts
    │   ├── m3_cv/                    # Vision implementation
    │   ├── nlp/                      # NLP implementation
    │   ├── data/                     # Catalog mappings and data resources
    │   ├── evidence/                 # Evaluation and integration evidence
    │   ├── docs/                     # Technical documentation
    │   ├── qa/                       # Evaluation and QA utilities
    │   ├── tests/                    # Backend regression tests
    │   ├── m3_tests/                 # Vision regression tests
    │   └── scripts/                  # Launch and verification utilities
    ├── frontend/
    │   ├── app.py                    # Streamlit entry point
    │   ├── smartlisting_ui/          # UI, client, assistant and reports
    │   └── tests/                    # Frontend regression tests
    ├── run_live_demo.py              # Isolated local launcher
    ├── verify_bundle.py              # Release integrity check
    ├── BUNDLE_SHA256SUMS.txt
    ├── FINAL_RELEASE.md
    └── REVIEW_LIFECYCLE_UPDATE.md
```

## 🚀 Quick start

The following Windows PowerShell instructions use CPU PyTorch for the core model. Python 3.11 and Git must be installed. Optional CLIP and Ollama are not required to run the core application. No retraining is needed.

### 1. Clone and verify

```powershell
git clone https://github.com/nhahub/NHA-5-063.git
cd NHA-5-063/03-Implementation
py -3.11 verify_bundle.py
```

The packaged release manifest is expected to report `PASS: 777 packaged file hashes match` for the unmodified submission bundle. This README belongs at the repository root, outside that manifest.

### 2. Install backend dependencies

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch==2.10.0 torchvision==0.25.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-cv.txt
.\.venv\Scripts\python.exe scripts\verify_release_hashes.py
cd ..
```

### 3. Install frontend dependencies

```powershell
cd frontend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..
```

### 4. Launch the stable local demo

```powershell
py -3.11 run_live_demo.py --no-llm --no-clip
```

| Service | Local URL |
|---|---|
| Seller application | http://127.0.0.1:8502 |
| OpenAPI / Swagger | http://127.0.0.1:8001/docs |
| Backend health | http://127.0.0.1:8001/health |

Press `Ctrl+C` to stop both services. Each launcher invocation creates an isolated demo database and upload directory. To retain data across invocations, preserve these paths and use the configured backend startup; a new demo launch does not automatically reopen a previous run.

### 5. Optional enhanced AI mode

From `03-Implementation`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-clip-experimental.txt
.\.venv\Scripts\python.exe scripts\download_experimental_clip.py
cd ..
```

Install Ollama separately and ensure its local service is running before pulling a model:

```powershell
ollama pull qwen3:4b-instruct
py -3.11 run_live_demo.py
```

Alternative commands (stop the current launcher first):

```powershell
py -3.11 run_live_demo.py --technical
py -3.11 run_live_demo.py --llm-model qwen2.5:1.5b
py -3.11 run_live_demo.py --no-llm --no-clip
```

Pull the lightweight model separately before selecting it. Technical mode is for local diagnostics and is not an access-control boundary. The launcher does not download models automatically. See [launch documentation](03-Implementation/FINAL_RELEASE.md) for additional flags.

## 🔌 API reference

The local API is documented interactively at `/docs`. The following endpoints are implemented in the submission source.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Functional service and provider status |
| POST | `/uploads/images` | Validated local image upload |
| POST | `/assess` | Execute multimodal listing assessment |
| GET | `/listings/{listing_id}` | Retrieve stored listing/assessment |
| GET | `/review-queue` | Read prioritized review records |
| GET | `/listings/{listing_id}/decisions` | Retrieve decision history |
| POST | `/listings/{listing_id}/decisions` | Record explicit seller decision |
| POST | `/listings/{listing_id}/reassessments` | Recheck saved title and persist linkage |
| GET | `/listings/{listing_id}/reassessments/latest` | Read latest linked comparison |
| GET | `/quality-analytics` | Read aggregate assessment/decision counts |

```mermaid
sequenceDiagram
    actor Seller
    participant UI as Streamlit
    participant API as FastAPI
    participant AI as Assessment engine
    participant DB as SQLite
    Seller->>UI: Submit photo and title
    UI->>API: Upload image and assess
    API->>AI: Extract and compare evidence
    AI-->>API: Findings and permitted suggestions
    API->>DB: Store assessment
    API-->>UI: Assessment result
    Seller->>UI: Accept or edit correction
    UI->>API: Save decision
    API->>DB: Preserve decision
    Seller->>UI: Reassess saved title
    UI->>API: Request linked reassessment
    API->>AI: Recheck original photo with saved title
    API->>DB: Store new assessment and link
    API-->>UI: Updated result and review lifecycle
```

## 🧪 Testing and reproducibility

Latest packaged review-lifecycle release report records:

| Verification | Recorded result |
|---|---:|
| Backend regression | 807/807 passed |
| Frontend logic regression | 121/121 passed |
| Immutable packaged files | 777/777 hashes matched |
| REAL primary-model + SQLite smoke | Passed, including 50-to-100 linked recheck and DB reopen |

These are release-report results, not a continuously running CI badge. Streamlit interactive tests were not run in the build environment. Browser and optional-model verification are separate acceptance activities.

Run backend and frontend suites from `03-Implementation`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q tests qa/evaluation m3_tests
cd ../frontend
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest -q
cd ..
```

Additional isolated diagnostics:

```powershell
.\backend\.venv\Scripts\python.exe smoke_integrated.py
.\backend\.venv\Scripts\python.exe smoke_quality_features.py
.\frontend\.venv\Scripts\python.exe smoke_local_assistant.py
```

The local assistant diagnostic requires a running local model service for actual LLM-path verification. A correct fallback response alone does not prove LLM execution.

## 🔐 Safety, privacy and limitations

- Human approval and successful reassessment are required for verified resolution; nothing is automatically published.
- Low-confidence and ambiguous images can remain undetermined. Rare classes and challenging colors have weaker performance than common product types.
- The application evaluates only coarse product type and color, not material, authenticity, brand, exact subtype, price or all listing attributes.
- Analytics counts assessments rather than distinct review tickets. Historical assessment records are retained.
- The local demo is not a production multi-tenant service. Do not expose the backend, Ollama endpoint, private data or diagnostics to the public internet.
- A temporary tunnel is not permanent hosting or authentication. Use independently verified access controls for any external demonstration.
- Do not commit secrets, local databases, uploads, virtual environments, downloaded optional models or raw datasets. Review artifact licenses and sample data before public redistribution.
- No independent end-to-end certification or production SLA is claimed.

## 📚 Documentation

| Resource | Description |
|---|---|
| [Project documentation](01-Project-Documentation/) | Project-level deliverables |
| [System design and analysis](02-System%20Design%20%26%20Analysis/) | System analysis and design |
| [Final release guide](03-Implementation/FINAL_RELEASE.md) | Launcher, assistant and acceptance instructions |
| [Review lifecycle update](03-Implementation/REVIEW_LIFECYCLE_UPDATE.md) | Latest persistence and queue semantics |
| [API contract](03-Implementation/backend/docs/API_CONTRACT.md) | Backend contract reference; live OpenAPI reflects current routes |
| [M3 evaluation](03-Implementation/backend/evidence/m3_cv/evaluation_summary.md) | Frozen CV metrics and evidence |
| [Experimental vision](03-Implementation/backend/docs/EXPERIMENTAL_VISION.md) | Optional visual diagnostics |
| [Advisory fusion update](03-Implementation/CV_ADVISORY_UPDATE.md) | Validation-only color candidate research |
| [Seller Copilot](03-Implementation/frontend/SELLER_COPILOT.md) | User experience and guidance |

Older milestone documents may describe previous implementations. For current review behavior, prioritize the review lifecycle update and live API schema over historical instructions.

## 👥 Project contributors

SmartListing Copilot is a collaborative academic project integrating six workstreams: NLP and mismatch detection, data engineering, computer vision, backend and policy integration, frontend/user experience, and evaluation/quality assurance.

See the project documentation and repository contribution history for individual contributions. No open-source license is asserted by this README; consult the repository owner and upstream model/data terms before reuse.

---

<div align="center">

**SmartListing Copilot**

*Evidence first. Human control always.*

Academic project · NHA-5-063

</div>
