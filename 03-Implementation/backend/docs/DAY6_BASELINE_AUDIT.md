# Day 6 baseline audit

Authoritative application: `smartlisting-copilot-day5 (1).zip`. The original archives were separately extracted; no original upload was modified. Baseline: **454 passed in 12.62s** (`evidence/baseline.txt`). Python 3.13.5, Linux, SQLite 3.46.1. Exact core package versions and input hashes: `evidence/source_inventory.json`; pinned install list: `requirements-tested.txt`.

| Component | Source | Contract / dependencies | Status and limitations |
|---|---|---|---|
| FastAPI / Pydantic / orchestrator | Backend Day 5 | app.main factory, seven shared models, provider protocols | Preserved; mixed mode and canonical adapter added; regression tests |
| Review policy, suggestions, decisions | Backend Day 5 | app/config.py, services, routes | Preserved provisional routing; transactional decision guard |
| SQLite | Backend Day 5, M2 raw SQLite archive | repository interface, migration 0001 | Day 5 fixes retained; WAL contention fix; persistence verified |
| NLP and mismatch | Kenzy NLP edited ZIP | actual RealNLPProvider / mismatch provider, EN/AR lexicons | Reused with narrow integration hardening; original contribution and checks archived; no neural model |
| Mapping | Samah mapping ZIP | composite article/sub/master category, colour family, target labels | versioned adapter; ambiguous mappings surfaced; six composite discrepancies |
| Processed splits / synthetic | Samah processed ZIP | master_5, colour_family, IDs, synthetic provenance | original bytes preserved; no resplitting; source-level audit |
| Manual cases | Samah manual ZIP | held-out source IDs, draft verdicts | 60; final labels and admission missing; disagreements to adjudicate |
| Independent QA | Hania M6 ZIP | metrics, manifest, threshold gate, independent API/DB tests | separate qa/ package; 24 tests pass; real metrics blocked |
| CV | Day 5 deterministic fixtures | CVProvider.predict -> VisualEvidence | MOCK only; no verified weights/implementation/raw images |
| Requirements and planning | uploaded FRS (16 Oct) and v1.2 task plan (16 Nov) | scope, owners, proposed policies | later title-only and master_5 decisions take precedence; no supervisor approval implied |

Kenzy's archive also contains an older backend snapshot; it was not copied wholesale. The M2 raw SQLite implementation was not substituted for the newer Day 5 repository. Hania's processed splits are byte-identical to the supplied M2 splits. `evidence/file_changes.json` provides exact source-file comparison, including retained original tests. No raw image archive is included.
