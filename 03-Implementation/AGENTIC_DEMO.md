# SmartListing Agentic Copilot — latest demo guide

See **FINAL_RELEASE.md** for the current conversational assistant, Qwen3 model selection/warm-up, Windows launch, acceptance tests, submission packaging and optional protected Quick Tunnel. The earlier five-question guidance interface has been superseded by a bounded per-listing free-text conversation. The backend and review policy remain unchanged. The local language model selects an intent and approved retrieval card; application read tools construct factual responses. It is not unrestricted LLM-generated text or autonomous publication.

Launch on an existing Windows setup:

```powershell
py -3.11 verify_bundle.py
py -3.11 run_live_demo.py
```

The local demo is isolated at http://127.0.0.1:8502. Use `--technical` only in a local team/committee session, `--llm-model qwen2.5:1.5b` for a lighter installed model, or `--no-llm --no-clip` for the stable primary-model fallback. No new training or downloads are performed by the launcher. Real Ollama and browser acceptance are still required before final sign-off.
