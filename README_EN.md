[한국어 / Original README](README.md) | **English overview**

# AI CASE FILE

**Individual university LLM course project — Korean-language interactive detective game.** The player asks suspects free-form questions, examines evidence and submits a deduction. Qwen3-8B with QLoRA handles dialogue; Python controls case facts, evidence access and deterministic verdicts. VLM observations are kept separate from verified evidence.

## Architecture and results
- FastAPI session → case state and dialogue memory → sparse/adaptive dense retrieval → Qwen3 dialogue and response validation.
- Qwen3-Embedding-0.6B for retrieval; Qwen3-VL-2B-Instruct for image observation.
- 24 held-out reference responses: V1 assistant NLL decreased from 3.171 to 0.659; not proof of reasoning ability.
- On 16 relevant questions, Recall@3 increased from 62.5% (sparse) to 84.375% (adaptive); this small sample does not establish general superiority.
- Original server: 434 software tests passed and five image observations executed. Independent Windows CPU environment: 433 passed, one POSIX-specific test excluded. The CPU demo is rule-based, not live model inference.

## Run and review
Start with [Getting started](LLMfinal/GETTING_STARTED.md), [architecture](LLMfinal/docs/ARCHITECTURE.md), [training reproduction](LLMfinal/training/TRAINING_REPRODUCTION.md) and [complete submission](LLMfinal/README.md). The public release has rights-cleared replacement visuals rather than original demonstration media; do not treat replacements as proof of original execution.

## Contribution and limits
I chose the project direction, reviewed experiments and errors, decided improvements, and organized the final presentation and report. ChatGPT assisted research and drafting; Codex assisted code, tests and repository maintenance. See [contribution details](LLMfinal/docs/AI_USAGE_AND_CONTRIBUTIONS.md). A new Linux GPU full-model run is not yet verified. Existing training artifacts, code and rights limitations are documented in the Korean README.

## Further details
The original README remains the canonical full documentation; this concise English companion preserves the verified scope and limitations. [Portfolio](https://jun5007.github.io/) · [GitHub profile](https://github.com/jun5007)

[실행 경로 및 보존 구조 / Repository layout](REPOSITORY_LAYOUT.md)
