# SmartListing Copilot — submission release candidate

**Freeze candidate · 3 December 2026**

Use this document as the latest launch and acceptance guide. Older design and integration documents record earlier milestones and should not be mistaken for the current interface. The package preserves the existing backend, model weights, threshold policy, evaluation artifacts, stored-decision API and seller-controlled review workflow. It includes a real MobileNetV3 model and an optional advisory CLIP/TTA path. No new training is required.

## What the system actually does

- Product type and color checks compare independent visual evidence with title-extracted attributes. Descriptions are stored but are not an additional extraction input. The system supports five canonical product categories and 13 canonical color families.
- The backend determines match, conflict or uncertainty. CLIP/TTA candidates and visual agreement are advisory; the assistant cannot turn a low-confidence finding into a confirmed result. A provider failure is not a product mismatch.
- Seller mode presents plain-language explanations, actual supported/likely attributes, title suggestions, a type-and-color consistency score, saved correction reassessment, analytics and reports. The score is not a guarantee of overall product quality.
- Ask Copilot now accepts free-text questions in a per-listing conversation, with up to eight recent turns retained in the browser session. The last question and recognized intent are used for follow-ups. A new listing gets a separate context.
- A six-stage, multi-role orchestration runs visual evidence, language evidence, quality/policy, local policy retrieval, optional Ollama semantic routing, and validated read-only response assembly. It selects a relevant policy card from a small tagged, query-ranked knowledge base. Qwen3 4B Instruct is the preferred local language model. The lightweight Qwen2.5 1.5B model is a backup if the primary is not installed or returns a missing-model error. Other service failures, timeouts, invalid plans, or concurrent requests use deterministic guidance rather than loading another model under pressure.
- The language model returns a constrained JSON intent and approved knowledge-card ID. The final answer is assembled from actual assessment findings, available proposed wording, current saved-decision state, recorded comparison and approved policy. This is bounded retrieval-augmented semantic planning and read-only tool dispatch, not unrestricted text generation, a vector database, six independent LLMs, or an autonomous publishing agent. Clear explicit question intents and allowed card IDs are validated; arbitrary model text is never rendered. Unvalidated token streaming is deliberately not exposed.
- Only the existing explicit Accept suggestion / Save edit / Ignore and Reassess saved title controls can create review decisions or new assessments. Chat itself cannot write, delete or publish anything. The original listing is preserved.
- Technical mode shows actual visual evidence, model scores, policy reason codes, workflow trace, retrieval source IDs, actual local LLM status and timings when reported. This is a local presentation mode, not a security boundary.

## Existing Windows installation: update and run

Stop all old project servers with Ctrl+C. Extract `SmartListing_Final_Update.zip` under Downloads. From PowerShell:

```powershell
$update = "$HOME\Downloads\SmartListing_Final_Update\smartlisting-copilot"
$project = "$HOME\Downloads\SmartListing_Integrated_Backend_Frontend_Fixed\smartlisting-copilot"
Copy-Item -Path "$update\*" -Destination $project -Recurse -Force -ErrorAction Stop
cd $project
py -3.11 verify_bundle.py
```

Keep the existing `.venv` directories, `backend/local_models/clip`, Ollama models and existing SQLite database. This patch is cumulative. It does not contain or replace local databases or virtual environments.

For this student's already configured machine (Ollama and both Qwen models installed):

```powershell
# Optional integrated live Ollama check, without writing the project database:
.\frontend\.venv\Scripts\python.exe smoke_local_assistant.py
# Start the actual isolated demonstration:
py -3.11 run_live_demo.py
```

Open http://127.0.0.1:8502 when Streamlit starts. The backend runs on 8001. The launcher checks health, selects the locally installed Qwen model, requests warm-up with a 30-minute keep-alive and then starts the UI. The warm-up may take longer on a cold machine. No new downloads are performed by the launcher. Each launch creates an isolated demo DB and uploads directory under `demo_runs`. Nothing touches the normal project database. Ctrl+C stops both children.

If the assistant or machine is slow, use one of these alternatives (stop the existing launcher first):

```powershell
py -3.11 run_live_demo.py --llm-model qwen2.5:1.5b
py -3.11 run_live_demo.py --no-llm --no-clip
py -3.11 run_live_demo.py --technical
```

The first selects the already installed lightweight model. The second runs the frozen primary vision and contextual offline guidance. The third is for a local technical explanation to the committee. Do not expose technical mode publicly. If necessary, `--no-warmup` skips preload; the assistant will fall back if an actual query times out. Do not run both LLMs continuously or restart heavy models unnecessarily. If another program is using the ports, stop it or use the launcher `--backend-port` / `--frontend-port` options.

## Clean submission archive

`SmartListing_Submission_Candidate.zip` contains the complete immutable project files, original trained MobileNet checkpoint, mappings, tests and evaluation artifacts. It does not include `.venv`, local Ollama/CLIP downloads, raw train/val/test image archives, the seller's working database, or runtime uploads. The recipient can install the existing backend/frontend dependencies as documented in `README_FIRST.md`; no new training is needed. CLIP and Ollama are optional. To reproduce the complete hybrid demonstration on a second machine, install the existing CLIP requirements, run the supplied `backend/scripts/download_experimental_clip.py`, and install/pull the chosen Ollama model. These are downloads, not training. The package itself cannot be called a cloud deployment.

## Local acceptance and freeze checklist

1. Run `verify_bundle.py` and confirm all immutable hashes match. Launch the demo. Check that the normal seller UI has no model-specific jargon or raw diagnostics.
2. Use a known brown handbag image and the title `Women's Red Leather Handbag`. Category: Accessories. The system should identify a color conflict when the evidence is sufficient, suggest the brown title, and show 50/100 when the type matches. Do not assume a new image will have the same confidence. For a reproducible backup case, use the included `backend/tests/real_images/50613.jpg`, title `Blue shirt`, description `Everyday apparel`, category Apparel. The real smoke verified Grey shirt as the proposed correction, with a 50-to-100 consistency recheck.
3. Open Ask Copilot and ask `Why am I seeing this result?`, `What is my score?`, `Can you fix it for me?` and `Can you publish this?`. Check the answers refer to the current product, use only actual suggested wording, and leave the seller in control. Inspect the technical trace or run `smoke_local_assistant.py` to confirm actual Ollama planning; a correct fallback answer is not evidence that the LLM was used.
4. Accept a valid suggestion and select Reassess saved title. Check that the actual before/after scores and review state are shown. Ask `Did it improve after correction?`. Verify the original record remains separate, and prepare/download the HTML quality report.
5. Check Analytics and the review queue. Test the uncertain black flip-flops and wrong-type yellow dress to demonstrate that advisory visual evidence does not bypass the review policy.
6. Stop and start `--no-llm --no-clip`; verify core operation without the optional models. Keep this fallback for the defense. After these checks, freeze the code and rehearse the demo rather than add new features.

## Validation and measured limitations

This release changes frontend assistance, launcher, tests and documentation only. The backend manifest of 718 packaged files remains unchanged, including the original checkpoint. The final build passed 107 pure frontend/logic/API-client tests, and an isolated REAL MobileNet + SQLite smoke (with experimental readers and Ollama disabled) that exercised contextual advice, correction from 50 to 100 consistency points, stored decision, reassessment, analytics, report and persistence after reopening. Python syntax is checked for 3.11 compatibility. Local LLM transport, JSON validation, timeout, model selection, missing-model backup, concurrent-request fallback and warm-up are covered by simulated tests. Streamlit and real Ollama were not available in the build environment; actual browser/LLM acceptance on the student's machine remains required. Backend regression was not rerun in full for this frontend-only revision; prior backend tests remain historical, not new results. No public deployment has been verified.

Observed on the student's RTX 3050 6 GB machine, using one repeated short Qwen3 API prompt: cold total 17.9107 s (load 15.5132 s), warm total 2.0227 s (load 0.0127 s), generation throughput 40.31 tokens/s for the first request. The warm request was about 8.85 times faster. This is a single repeated-prompt benchmark, not a mean over a production workload or a measured end-to-end multimodal latency. The final conversational prompt differs from that benchmark.

## Optional external demonstration (after local acceptance)

Use a temporary authenticated Cloudflare Quick Tunnel only for the isolated seller-mode demo, with non-sensitive sample data. See https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ and install the current cloudflared version. With the local demo running, test:

```powershell
cloudflared tunnel --url http://127.0.0.1:8502 --allowed-mail committee@example.com
```

Replace the placeholder with actual authorized viewer addresses, verify email/PIN authentication from a second browser, and share the generated URL only after that check. If authentication is unavailable, do not expose the demo publicly. All authorized viewers share the isolated demo DB; the app is not a production multi-tenant deployment. Never tunnel the backend or Ollama ports. The laptop must stay online; a Quick Tunnel is not permanent cloud hosting and has no uptime guarantee. Local demonstration is the recommended primary defense plan.
