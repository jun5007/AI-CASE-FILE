# 기반 모델·학습 어댑터 안내

이 프로젝트는 **CPU 규칙 기반 체험**, **기존 학습 어댑터를 이용한 실제 AI 추론**, **QLoRA 재학습**을 구분한다. 세 작업은 필요한 파일과 하드웨어가 다르다.

## 1. 실제 AI 게임 실행용 기반 모델

다음 세 파일은 GitHub에 포함되지 않는다. `reproducibility/download_base_models.py`가 고정 리비전에서 다운로드하고 파일 크기와 SHA-256을 검사한다.

| 모델 / 고정 파일 | 기능 | 파일 크기 | 실행 필요 여부 |
|---|---|---:|---|
| Qwen3-8B Q4_K_M GGUF | 용의자 대화 생성 | 5,027,783,488 bytes · 5.03 GB | LLM 대화에 필요 |
| Qwen3-Embedding-0.6B Q8_0 GGUF | Dense RAG 검색 | 639,150,592 bytes · 0.64 GB | Dense/Adaptive 검색에 필요 |
| Qwen3-VL-2B-Instruct `model.safetensors` | 이미지 관찰 | 4,255,140,312 bytes · 4.26 GB | VLM 이미지 관찰에 필요 |
| **합계** | 가중치 3개 | **9,922,074,392 bytes · 9.92 GB** | 전체 AI 기능 기준 |

위 파일 크기는 10진 GB 기준으로 반올림했다. 토크나이저·설정 메타데이터, 캐시, Python 가상환경, llama.cpp 빌드 산출물 및 임시 파일은 포함하지 않는다. 설치 디스크는 9.92 GB보다 더 필요하다.

다운로드 스크립트:

```bash
python reproducibility/download_base_models.py --root "$RUNTIME" --download
```

실제 Linux 전체 설치 스크립트 `reproducibility/setup_linux_runtime.sh`가 위 다운로드를 자동 실행한다. 스크립트에 각 모델의 저장소, 고정 revision, 파일명, 정확한 바이트 크기 및 SHA-256이 기록되어 있다.

## 2. Git LFS로 제공하는 학습 어댑터

V1, V2 R1, V3 Fast의 학습 결과는 각각 PEFT safetensors와 llama.cpp용 GGUF 변환본으로 제공한다.

- PEFT 어댑터 3개: 각 87,360,584 bytes
- GGUF 어댑터 3개: 각 43,682,080 bytes
- 6개 가중치 파일 합계: 약 393 MB

저장소 루트에서 다음 명령으로 받는다.

```bash
git lfs pull
```

실제 다운로드한 파일의 크기와 SHA-256은 [trained_model_manifest.json](trained_model_manifest.json)에 기록되어 있다. 실행 준비 스크립트는 세 GGUF 어댑터를 격리 런타임에 배치하고 SHA-256을 다시 확인한다.

**주의:** Git LFS 어댑터만으로는 게임을 실행할 수 없다. 각 어댑터가 학습된 기반 모델이 별도로 필요하다.

## 3. 재학습용 전체 기반 모델

QLoRA 학습에는 위의 5.03 GB Q4 GGUF 추론 모델이 아니라, 고정된 Qwen3-8B safetensors snapshot이 필요하다.

- 저장소: `Qwen/Qwen3-8B`
- 고정 revision: `b968826d9c46dd6066d109eabc6255188de91218`
- 가중치: 5개 shard, 합계 16,381,516,776 bytes (약 16.38 GB)
- 다운로드: `reproducibility/download_training_model.py --download`

이 크기는 가중치 shard만의 합계다. 학습용 Python/CUDA 환경, 데이터, optimizer 상태, checkpoint 저장 공간은 추가로 필요하다. 학습 환경과 실제 실행 순서는 [QLoRA Training Reproduction Guide](../training/TRAINING_REPRODUCTION.md)를 따른다.

## 4. 모델 없이 가능한 작업

| 작업 | 기반 모델 필요 여부 | 실제 LLM/VLM 추론 |
|---|---|---|
| GitHub 코드·보고서·PPT 열람 | 불필요 | 아니오 |
| `check_submission.py --metadata-only` 파일 점검 | 불필요 | 아니오 |
| CPU 규칙 기반 게임 체험 | 불필요 | 아니오 |
| 실제 용의자 대화 생성 | Qwen3-8B Q4 GGUF + 어댑터 필요 | 예 |
| Dense/Adaptive RAG 임베딩 | Qwen3-Embedding-0.6B 필요 | 예 |
| 이미지 관찰 | Qwen3-VL-2B-Instruct 필요 | 예 |
| QLoRA 재학습 | 전체 Qwen3-8B, 승인된 데이터 및 GPU 필요 | 학습 수행 |

따라서 Qwen 모델을 설치하지 않아도 저장소 열람, 정적 검사, CPU 규칙 기반 체험은 가능하다. 그러나 이를 실제 AI 모델 실행으로 설명해서는 안 된다.

## 5. 데이터 이용 범위

V3 학습에 사용된 AI Hub 원본·가공 대화·토큰화 파일·복원 매핑은 재배포하지 않는다. V3 어댑터를 이용한 추론에는 해당 원본 학습 데이터가 필요하지 않지만, **과거 V3 학습을 동일하게 재현하려면 승인된 원본과 기존 매핑이 필요**하다.

실제 추론 환경은 Ubuntu 24.04, Python 3.12, CUDA 12.8 도구체인과 CMake/C++ 컴파일러를 기준으로 구성했다. 원래 실험 GPU는 RTX 4070 12GB이며, VLM worker는 추론 전 GPU 여유 메모리 6GiB 이상을 확인한다. 이는 기록된 실행 환경과 코드의 사전 조건이며, 다른 장비에서의 성공을 보장하지 않는다.

독립 Linux GPU 전체 게임 실행과 GPU 재학습은 별도 검증이 남아 있다.
