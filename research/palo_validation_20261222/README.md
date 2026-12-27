# PALO 검증 (2026-12-22): 태그 장착각과 전역 회전 오차

> 주의(2026-12-27): 정책 검증의 합성 s 결과(3개 주행, 48경로), Stage 3 N2, Stage 4 각도 탐색, Stage 5 앵커 수는 s와 맞지 않는 스테이션 모델로 계산해 결론을 보류함. 재실행 중이므로 인용하지 말 것. 실측 s 결과는 해당 없음.

Dual-LP UWB 태그의 장착각을 바꿔 전역 회전 오차를 줄일 수 있는지, 그리고 그것이 설치 앵커 수 절감으로 이어지는지를 단계별로 검증한 기록이다. 검증 대상은 16쪽 가이드 "태그 장착각에서 앵커 수까지"(PALO verification guide, 2026-12-22)와 그 재현 키트다.

**전부 오프라인 계산과 시뮬레이션이다. 태그를 실제로 기울인 측정은 없다.** 아래 결과를 실측 정확도로 읽으면 안 된다.

## 결론

| 명제 | 지지되는 범위 | 지지되지 않는 범위 |
|---|---|---|
| 1. 설계 원리 | 최적 장착각 식은 정확하다. 직접파에서 Loop·B는 45° 부근, Zigzag는 0° 부근이 유리하다 | 실제 최적각, 부호 선택, 혼합 경로에서 하나의 각도 |
| 2. 구조적 기여 | 단일 앵커 거리로 구별되지 않는 회전에 편파가 국소 정보를 준다. Loop·B에서는 기울이면 시뮬레이션 헤딩 손실이 대체로 준다 | 실측 헤딩 오차 감소, 경로와 무관한 개선, 180° 모호성 해소 |
| 3. 인프라 기여 | 전 구역 판정 방법과 통계는 맞다 | 앵커 수와 비용에 대한 데이터는 없다 |

- 관측 모델 2종 × 잡음 가정 2종, 네 조합 모두에서 "유지 권고"로 나온 태그 각도는 없다.
- 양의 각도와 음의 각도의 우열은 잡음 가정에 따라 뒤집힌다.
- +45°는 Zigzag에서 네 조합 모두 손실이다.
- 태그 영점이 1° 틀리면 헤딩 손실이 0.16–1.13° 늘어난다. 영점 교정이 각도 선택만큼 중요하다.

## 단계

각 단계의 판정 기준은 결과를 보기 전에 계획서에 고정했다. 실행은 별도 세션이 했고, 감사 세션이 핵심 수치를 다시 계산했다(`audit/`).

| 단계 | 계획서 | 보고서 | 요약 |
|---|---|---|---|
| 0. 가이드·키트 검증 | [VERIFICATION_PLAN_KO.md](VERIFICATION_PLAN_KO.md) | [stage0/REPORT_KO.md](stage0/REPORT_KO.md), [stage0/REPORT_B_KO.md](stage0/REPORT_B_KO.md) | 키트 재현 16,743셀 차이 0. 명제 1·2의 식 성립. 가이드 7쪽 표의 `0.093`은 `0.092`가 맞다. `certify_area.py`에 조용히 합격시키는 입력 4가지 |
| 1. 원본 FFD 직접파 재계산 | [STAGE1_PLAN_KO.md](STAGE1_PLAN_KO.md) | [stage1/REPORT_KO.md](stage1/REPORT_KO.md) | 5° 격자 보간이 아니라 원본 FFD로 144개 각도를 직접 계산. 키트 후보 표와 0.009% 이내로 일치 |
| 2. 다중경로 RT 관측 재생성 | [STAGE2_PLAN_KO.md](STAGE2_PLAN_KO.md) | [stage2/post/REPORT_KO.md](stage2/post/REPORT_KO.md), [stage2/loop_rt/REPORT_KO.md](stage2/loop_rt/REPORT_KO.md) | Loop RT 4,723위치 신규 생성. 13개 각도의 관측을 후처리로 생성. 직접파 모델과 첫 경로 처리의 차이가 음의 각도에서 가짜 끌림을 만든다. 다중경로에서의 정보량은 근사가 맞지 않아 결론에 쓰지 않는다 |
| 3. 필터 비교 | [STAGE3_PLAN_KO.md](STAGE3_PLAN_KO.md) | [stage3/REPORT_KO.md](stage3/REPORT_KO.md) | 기준선(H0/H1/H2) 재현. 13개 각도 × 3경로 × 모델 2 × 잡음 2 × seed 20 |
| 다음: 실내 재장착 실측 | [PREREG_REMOUNT_DRAFT_KO.md](PREREG_REMOUNT_DRAFT_KO.md) | 없음 | 사전 등록 초안. 입력 칸이 비어 있고 확정되지 않았다 |

## Stage 4–6 시뮬레이션 (2026-12-22–23 추가)

실측 전에 "동시 개선(4) → 설치 수(5) → 비용(6)"을 시뮬레이션으로 확인하려 했다. 계획과 판정은 [STAGE4_6_PLAN_KO.md](STAGE4_6_PLAN_KO.md)에 있다. **세 질문 모두 지지도 기각도 되지 않았다.** 관측 생성기가 0° 실측 필터 결과를 재현하지 못했고, 새 각도와 새 앵커 지점의 실측이 없다. 아래는 "결론이 어느 가정에 좌우되는가"의 기록이다.

| 레인 | 보고서 | 요약 |
|---|---|---|
| K. 점검 묶음 검증 | [stage4/kitcheck/REPORT_KO.md](stage4/kitcheck/REPORT_KO.md) | 검산 재실행 차이 0. 판정 도구 세 개는 계산이 맞지만 입력 실수 24가지에 조용히 틀린 결론을 낸다 |
| G. 0° 관측 생성기 | [stage4/gen/REPORT_KO.md](stage4/gen/REPORT_KO.md) | 남긴 경로의 필터 재현 실패(합성/실측 H2: Loop 7.16/5.36°, Zigzag 6.61/2.03°, B 7.29/3.79°) |
| E. 각도 후보 탐색 | [stage4/explore/REPORT_KO.md](stage4/explore/REPORT_KO.md) | ±22.5°는 잔차 가정에 따라 개선과 손실이 갈린다. +45°는 Zigzag에서 손실 |
| M. 다중 앵커 후보 RT | [stage5/rt/REPORT_KO.md](stage5/rt/REPORT_KO.md) | 후보 8곳 × 8,830위치. 후보는 도면 없이 임의 선정 |
| S. 배치·방식 비교 | [stage5/est/REPORT_KO.md](stage5/est/REPORT_KO.md) | 확정 기준을 만족한 방식이 앵커 4대까지 없다. 편파 방식의 설치 수 이득 0칸 |

- 검증 대상인 Stage 4–6 점검 묶음은 `kit46/`(수정 없음)이다.
- 다중 앵커 trace(후보별 tar 8개, 9.2 GiB)는 GitHub에 없다. 소유자의 Google Drive 폴더 `PALO_VALIDATION_20261222_STAGE5_MULTI_ANCHOR_TRACE`에 있고, 파일별 해시는 `stage5/rt/out/C*_SERVER_SHA256SUMS`다.
- 캐시, 가상환경, 재실행용 저장소 사본은 올리지 않았다.

## 감사 세션의 재계산

| 파일 | 다시 계산한 것 |
|---|---|
| `audit/audit_check.py`, `.log` | 키트 재현 전체, 가이드 7쪽 표 값, 영점 오차 표, 명제 1 최적각 |
| `audit/audit_stage1.py`, `.log` | 원본 직접파 모델로 0° 재현과 후보 9개 × 3경로 |
| `audit/audit_stage2.py`, `.log` | Loop의 회전 끌림·모델 차이·포트 전력, 0° 채널 재현 표본 |
| `audit/audit_stage3.py`, `.log` | Zigzag 기준선 재실행, 판정 표 144칸 |
| `audit/audit_s46_k.py`, `_e.py`, `_s.py`, `.log` | Stage 4 도구의 블록 ID 중복 재현, 각도 탐색 108칸, 배치 30개의 실패율 |

## 알려진 한계

- 세 경로(Loop, Zigzag, B)는 후보 선별에 이미 쓴 개발 자료다. 결과는 개발 세트 추정치이며 확증이 아니다.
- 경로마다 실주행이 한 번이다. 신뢰구간은 주행 간 변동을 담지 않는다.
- Stage 3의 "실측 잔차 재생" 조건은 0°에서 얻은 잔차가 장착각과 무관하다고 가정한다. 이 가정은 기울인 각도에 유리하게 치우쳤을 수 있다.
- 태그 회전이 거리 측정과 패킷 수신율에 주는 영향은 평가하지 않았다. RT에 수신기·잡음 모델이 없어 포화도 계산하지 않았다.
- RT 장면에 로봇 본체와 일부 산란체가 없다.
- Stage 2의 포트 전력 기준과 Stage 3 종합 규칙(위치 악화를 손실로 세지 않음)은 설계가 부족했다. 소급해 바꾸지 않았고, 사전 등록 초안에서 고쳤다.
- Python 3.13.15에서 실행했다. 키트가 검증된 3.12.16에서는 확인하지 않았다.

## 데이터

| 자료 | 위치 |
|---|---|
| 재현 키트(검증 대상, 수정 없음) | `kit/` |
| Loop RT trace: 4,723위치와 ±0.5° 회전 946위치 | GitHub에는 없다(저장소의 Git LFS 예산 초과). 소유자의 Google Drive 폴더 `PALO_VALIDATION_20261222_LOOP_RT_TRACE`에 `loop_trace.tar`(672,522,240바이트), `loop_trace_rot.tar`(134,103,040바이트)로 있다. sha256은 `stage2/loop_rt/TAR_SHA256SUMS`에 있다 |
| trace 해시와 자세 표 | 묶음 파일 해시는 `stage2/loop_rt/TAR_SHA256SUMS`. 파일별 해시는 `stage2/loop_rt/trace/SERVER_SHA256SUMS`, `trace_rot/SERVER_SHA256SUMS`. 자세는 `LOOP_POSES.csv`, `ROT_POSES.csv` |
| 각도별 관측 배열과 자세별 표 | `stage2/post/out/{loop,bz,rt1,rot}/obs.npz`, `observations.csv.gz` |
| 필터 seed별 원자료 | `stage3/out/seeds_*.csv` |

## 여기에 없는 것

| 자료 | 위치 또는 재생성 방법 |
|---|---|
| 가이드 PDF | 올리지 않음. sha256은 `VERIFICATION_PLAN_KO.md`에 있다 |
| 입력 원자료 | 이 저장소의 `research/awpl_rotation_info_20261221`(브랜치 `claude/project-thread-9nxcuw`), `research/awpl_heading_rmse_vs_axes_20261221`(브랜치 `claude/project-thread-25c1mz`), B·Zigzag RT 패키지(브랜치 `data/f6-meastraj-rt-20261212`), root의 FFD bank(Git LFS) |
| 중간 캐시(`stage1/cache`, `stage3/cache`) | 각 단계 `scripts/`로 재생성 |
| 기존 B·Zigzag trace의 로컬 사본(`stage2/post/cache`) | 이번에 만든 자료가 아니다. 출처는 `stage1/out/R1_RT_PREP_KO.md` |
| 가상환경, 저장소 클론 | 재생성 가능 |

보고서와 스크립트 안의 경로는 실행한 PC의 절대 경로(`D:\SLAM_bot\PALO_validation\…`)다. 이 폴더가 그 `PALO_validation`에 해당한다.
