> Historical seller-interface milestone: the latest free-text conversation and Qwen3 routing supersede the fixed-question help described below. See `../FINAL_RELEASE.md` for current behavior, testing and launch instructions.

# Seller Copilot — friendly presentation and grounded assistance

## Scope
This update is additive and presentation-only. It consumes the existing REAL assessment and saved-decision API. No backend contract, routing thresholds, model weights, training labels, database migration or experimental-reader timeout changes. It never writes a decision or publishes anything without an existing seller action. Existing reviews, corrections, reassessment, analytics and export remain available.

## Seller mode (default)
- One practical recommendation, next step and plain-language photo/title comparison. Accepted evidence is preferred. For an unresolved color, agreement can supply a likely candidate, but it does not change the original finding. Competing colors remain explicitly uncertain. A color is not selected by taking the maximum across differently calibrated model scores.
- Color swatches are illustrative canonical colors, not measured shades. The consistency indicator reports a numeric score only when both supported details are resolved. Otherwise it says the check is incomplete; the technical possible range is preserved.
- The seller HTML report contains readable findings, saved decisions and available before/after comparison. Technical JSON is available in team mode.
- `Need help? Ask Copilot` answers five guided questions, using a local versioned playbook (`smartlisting_ui/seller_playbook.json`). Retrieval selects policy cards by assessment topic and question. Case-specific explanations and recommended actions come from the deterministic assessment-grounded workflow. This is a small structured knowledge base; it does not use a vector database.

## Project-team mode
Set `$env:SMARTLISTING_TECHNICAL_VIEW = "1"` **in the frontend terminal** before launching Streamlit. The results page exposes the technical evidence, model candidates and scores, reason codes, routing policy, provider status, service time, retrieved policy sources, guidance mode and audit download. Set the flag to `0` and restart to return to seller mode. This is a presentation flag for the local demo, not an authentication/authorization boundary.

## Optional local LLM integration — not required for the stable demo
The default assistant needs no new packages, credentials, network or model download. Its deterministic recommendation and retrieved guidance are available offline. An optional Ollama language model can rank the retrieved approved sentences to assemble a grounded response to a guided question. The language model cannot alter review state, predictions, confidence, corrections or persistence. It receives only the chosen question and local policy cards, not the seller title, description or image. Only the exact set of retrieved IDs is accepted; malformed, invented or incomplete selections fall back to the original approved sentences. The local HTTP call is made only when the seller presses Get advice; errors/timeouts fall back. This is constrained retrieval-augmented response assembly, not unrestricted free-text RAG or an autonomous publishing agent.

Optional Windows setup (only after the seller-mode demo has been tested): install Ollama from https://ollama.com/download/windows, start it, then in PowerShell `ollama pull qwen2.5:1.5b`. Set `$env:SMARTLISTING_GUIDE_LLM_ENABLED = "1"` and `$env:SMARTLISTING_GUIDE_LLM = "qwen2.5:1.5b"` in the frontend terminal before launching Streamlit. The integration uses `http://127.0.0.1:11434/api/generate` with structured JSON output. In technical mode, request help and check whether the last answer says `LLM-assisted policy selection` or `local policy fallback`. The model is not bundled. This optional live integration was not run against real Ollama weights in the build environment; mock response, invalid response and timeout tests passed. No free-text LLM claims or accuracy improvement should be presented as evaluated results.

## Verification
The previous cumulative scope/consensus patch was verified at 758/758. This update adds seller guide, knowledge cards and unit tests, preserving backend bytes. Build checks: 68 pure frontend/presenter/API client tests passed; the REAL MobileNet + SQLite quality smoke passed with experimental vision disabled, including original title preservation, saved correction, reassessment, persistence, analytics and readable report. Python 3.11 syntax was checked with the parser. Streamlit was unavailable in the build environment: full AppTest and actual browser checks are still required on Windows. The prior backend regression applies to the unchanged backend; it was not rerun here.

## Acceptance checks
1. Same yellow dress, correct and incorrect title/category: show the photo-supported type and likely Yellow if returned by the existing evidence; never convert tentative color into a confirmed finding.
2. Black flip-flops: show a supported Black candidate and simple confirmation advice, not a row of model scores. Correct title can still require review.
3. Brown handbag with Red title: accept a real backend suggestion and reassess; verify both records and the decision survive.
4. Open help, choose a question, press Get advice; inspect the answer and check fallback with the optional language service disabled.
5. Export the seller HTML and confirm it is readable, then enable team mode and inspect the raw technical evidence/audit. Test live Ollama separately if installed.
6. Run existing frontend AppTest suite on the Windows environment and freeze only after acceptance.
