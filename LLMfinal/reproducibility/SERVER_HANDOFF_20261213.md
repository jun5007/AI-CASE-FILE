# Remaining server work (2026-12-13)

Use the school desktop PowerShell and authorized SSH access. Do not modify original server files or retrain merely to recover artifacts.

- Locate and verify V1/V2/V3 LoRA adapter weights and configs, plus deployed GGUF adapters.
- Recover tokenized datasets from private/persona_sft_v2/tokenized_8b_v1, private/persona_sft_v3/tokenized_pilot_v2, private/corpus_expansion_v3/tokenized_korean_fast_384_r1; compare against expected_datasets.json. Respect source-data restrictions.
- Recover exact V3 preprocessing and tokenization scripts, settings and source provenance.
- Compare current server source against LLMfinal/source; collect missing current runtime assets and environment/version/launch instructions, without credentials.
- Verify actual model loading, game execution and tests; capture sanitized output and hashes.
- Archive only authorized files for transfer; exclude secrets, browser sessions, unrestricted raw external data copies, caches and unnecessary base weights.

V1/V2 reviewed datasets already committed. V3 processed four files are present locally according to matching user PowerShell hashes; no repeat download required if local copies remain intact. External-data redistribution permission and instructor acceptance of download instructions remain unresolved. Historical RAG backup is partial; additional local evidence and videos need review before registration. Full post-restore test run has not been independently verified in this commit.
