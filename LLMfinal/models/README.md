# 모델 출처와 실행 준비

V1·V2·V3 Qwen3-8B LoRA 어댑터는 각각 PEFT 가중치와 GGUF 변환본으로 포함된다. 여섯 가중치 파일은 Git LFS로 내려받는다.

```bash
git lfs pull
python reproducibility/check_submission.py
```

[어댑터 파일 해시](trained_model_manifest.json)는 제출된 바이트를 확인한다. 기반 모델 가중치는 용량 때문에 포함하지 않는다. [Qwen/Qwen3-8B의 고정 리비전 `b968826d9c46dd6066d109eabc6255188de91218`](https://huggingface.co/Qwen/Qwen3-8B/tree/b968826d9c46dd6066d109eabc6255188de91218)을 [다운로드 스크립트](../reproducibility/download_training_model.py)로 준비한다. Qwen 모델 페이지의 라이선스는 Apache-2.0이다.

PEFT 설정의 `base_model_name_or_path`는 공개 모델 식별자 `Qwen/Qwen3-8B`다. 정확한 학습 환경을 재현하려면 위 고정 리비전을 명시해 기반 모델을 먼저 로드하고 해당 버전의 어댑터를 적용해야 한다. 이 설정만으로 고정 리비전이나 자동 다운로드 여부가 보장되지는 않는다. 학습 출처와 원래 파일 해시는 [모델 provenance](../reproducibility/model_provenance.json)와 [기대 지표](../reproducibility/expected_metrics.json)에 기록되어 있다.

이번 공개 점검에서는 LFS 다운로드와 해시 무결성을 확인했다. 실제 Qwen 추론 및 GPU 학습은 실행하지 않았다. V3 학습 입력은 [데이터 이용 안내](../datasets/DATA_CARD.md)에 따라 이용자가 직접 승인받아 준비해야 한다.
