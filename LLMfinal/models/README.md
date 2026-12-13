# 모델 출처와 이용 범위

## Current submission status (2026-12-13)

The original trained artifacts are now included:
- V1/V2/V3 LoRA safetensors.
- V1/V2/V3 GGUF adapters.
- Three adapter configuration files.
- Original tokenizer and processor metadata.
- [Artifact hashes](trained_model_manifest.json).
- [Base model provenance](../reproducibility/model_provenance.json).

Run git lfs pull to obtain the six weight files.
Large base models are downloaded separately using
the provided reproduction scripts.

> The sections below preserve earlier research and recovery records. Where historical statements differ, the current status above takes precedence.

---


- [Model Card](MODEL_CARD.md)
- 고정 Base: [Qwen/Qwen3-8B revision b968826d9c46dd6066d109eabc6255188de91218](https://huggingface.co/Qwen/Qwen3-8B/tree/b968826d9c46dd6066d109eabc6255188de91218) (Apache-2.0, 공식 모델 페이지 기준).
- LoRA 어댑터 가중치와 병합 모델은 현재 저장소 및 확인된 백업에 미포함이다. 원본 학습 기록의 어댑터 해시는 [expected_metrics.json](../reproducibility/expected_metrics.json)에 보존했다. 모델 이용 조건·재배포 권리 검토 이후에만 배포한다.
