# 이중 편파 기반 헤딩 관측의 인과 분석 (2026-12-21 ~ 12-22)

최종 보고서: `P9/FINAL_REPORT_KO.md`. 진행과 결정 이력: `ORCHESTRATION_FLOW_KO.md`.

| 폴더 | 내용 |
|---|---|
| `P0` ~ `P9`, `P6b`, `P8b` | 단계별 계획(`PLAN_KO.md`), 코드(`code/`), 실행 출력(`runs/`, `results/`), 그림, 결과 문서, 해시 기록(`run_info.json`) |
| `audit` | 단계별 독립 감사 결과와 감사자가 쓴 재계산 스크립트(`*_scratch/`) |
| `briefs` | 각 단계 지시서 |

- 파일은 바이트 그대로 보관한다(`.gitattributes`의 `* -text`). 각 단계의 `run_info.json`에 적힌 sha256과 대조할 수 있다.
- 입력 자료(실측 원본, 기존 RT 결과, 기존 EKF 코드)는 이 저장소 밖에 있고, 경로와 sha256이 `P0/DATA_INVENTORY.md`와 각 단계의 `run_info.json`에 적혀 있다.
- 100 MB를 넘는 파일 하나(`P0/runs/huber_rf_full/RF_COMPONENT_TRACE.csv.gz`)는 `large_file_parts/`에 세 조각으로 나눠 보관한다.
