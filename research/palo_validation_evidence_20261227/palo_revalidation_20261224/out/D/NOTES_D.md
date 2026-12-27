# Lane D 메모: 0° 재생 (64173c59, 2026-12-24)

## 입력
| 입력 | 쓴 것 | 확인 |
|---|---|---|
| 코드 stage0–4 | wt_DE에서 `out\D\run\PALO_validation`으로 복사. worktree는 고치지 않음 | 64173c59의 LF 내보내기와 줄 끝만 다름 |
| `stage0/src/repo_A` (C6), `repo` | `D:\SLAM_bot\PALO_validation\stage0\src`에서 복사 | 25c1mz 4d93b472, 9nxcuw a0274f1e의 해당 연구 폴더 git blob과 50개, 38개 모두 일치 |
| `stage3/cache/rootB` | `D:\SLAM_bot\PALO_validation\stage3\cache\rootB`에서 복사 | 저장소에 없음. B 재생 게이트 해시가 `receipt.json`과 일치 |
| `stage2/post/out/{loop,bz,rot}` | 커밋에 있음 | |
| Loop trace 4,723개 npz | `D:\SLAM_bot\PALO_validation\stage2\loop_rt\trace` | `SERVER_SHA256SUMS` 4,723개 모두 OK. g7rt만 사용 |
| B·Zigzag trace, 자세 목록 | `D:\SLAM_bot\research\pol_heading_causal_20261221\P4\server_trace` | trace 파일별 해시는 대조하지 않음 |
| 원시 rfb5 캡처 | `D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\…` (manifest_D.csv) | **있음.** meas.py가 자체 sha256 검사 후 읽음. 원시에서 다시 계산한 s와 필터 입력의 최대차 5.0e-6 |

빠진 입력은 없다. 서버는 폴더 목록만 봤다.

## 실행
- `D:\SLAM_bot\PALO_validation\stage0\venv\Scripts\python.exe` 3.13.15, numpy 2.3.5, scipy 1.17.0, pandas 2.2.3 (처음 실행한 환경과 같은 venv).
- `stage4/gen/out`과 `cache`를 비우고 시작했다. 저장된 결과는 쓰지 않았다.
- `run\PALO_validation\stage4\gen`에서 `PYTHONUTF8=1 python -B scripts/…`: f0, meas, select_terms, holdout obs, holdout filter, check, g7rt(세 경로, `0 1 11`), check_new, g7. 모두 종료 코드 0 (`logs/exitcodes.csv`). 의존 관계가 없는 단계는 병렬.
- 경로 때문에 실행 중에 `run\research`, `run\artifacts`, `…\stage2\loop_rt\trace`를 원본으로 가는 junction으로 두었고, 끝난 뒤 junction만 지웠다. 다시 돌리려면 `New-Item -ItemType Junction`으로 각각 `D:\SLAM_bot\research`, `D:\SLAM_bot\artifacts`, `D:\SLAM_bot\PALO_validation\stage2\loop_rt\trace`에 만든다.
- 대조: `python -B compare.py` (manifest가 재실행 사본과 원본을 다시 해시한다).

## 줄 끝(CRLF)
저장된 `out/sha256.txt`는 Windows CRLF 출력의 해시라서 LF로 꺼낸 커밋 파일과 대부분 다르다. CRLF로 바꾸면 맞고, `coefficients.json`과 `f0.csv`는 처음 실행한 폴더의 파일과 해시가 맞는다(마지막 줄바꿈 없음). 실제 내용 차이는 없다.

## 실측 재생과 누락 슬롯
- 기준값(`real` 열, 가이드의 40.35/5.36 등)은 f0.py의 결과다. 기록된 거래만 쓰고 **누락 슬롯은 넣지 않는다**.
- `mix=real_all`은 실측값을 전체 슬롯 틀에 넣고 누락 슬롯을 NaN으로 남긴다. **누락 슬롯도 채점 시각에 들어간다.** 차이는 H1 최대 0.093°, H2 최대 0.012°.
- 합성, 거리만 실측, 편파만 실측은 모두 누락 슬롯을 포함한 틀이다.

## 변경 후 표
생성기를 바꾸지 않았으므로 없다. `gates_G1_G6_before.csv`는 변경 전 표다.

## 05쪽 경로 교차 검증에 필요한 것
- **기존 코드가 이미 이 구조다.** `evalg.SPLIT`이 두 경로에서 맞추고 셋째를 평가하며, 합성 20벌(`NSET`), 필터 초기값 10–29(`ekf.SEEDS`), 네 가지 입력(실측 전체, 합성, 거리만 실측, 편파만 실측)을 돌린다. 이번 `select_terms → holdout obs → holdout filter`가 현재 생성기의 교차 검증이다.
- 생성기를 고친 뒤에는 `gen.py`의 `fit`/`generate`만 바꾸고 같은 세 명령을 새 폴더에서 다시 돌리면 된다. 단일 명령은 아니다. 이번 소요는 병렬 실행 중 약 8분이었다.
- 빠진 것: (1) 거리만·편파만 실측은 H2만 돌린다. H1은 편파를 쓰지 않으므로 따로 필요하면 `holdout.py`의 J에 추가. (2) (커밋 원본 기준. 아래 확장에서 해결) `replay.csv`가 요구하는 seed별 값, 헤딩 P95, 위치 P95, 작업점 P95, 실패율, 최장 중단, 2σ 이탈은 저장하지 않는다. `one()`은 seed 중앙값·최소·최대와 위치 RMSE만 남긴다. stage3 `common.run/metrics`가 이 지표를 계산하지만 holdout에는 연결돼 있지 않다.
- 한계: 항의 후보 목록은 세 경로를 모두 본 뒤 정했고(PRERUN_CHOICES), 경로마다 주행이 한 번이다. 완전한 독립 검증은 아니다.

## replay 확장 (승인된 후속 작업)
- 고친 파일은 `run\PALO_validation\stage4\gen\scripts\holdout.py` 하나다(`holdout.diff`, LF 원본 기준). 새 계산식은 만들지 않았다. 헤딩·위치·작업점·2시그마는 stage3 `common.run/metrics`, 실패율·최장 중단은 stage4/explore의 `service()`를 그대로 부른다.
- 명령: `holdout.py check`(작업점 자체 점검), `holdout.py filter`. 실행마다 `common.run`의 상태 해시가 원본 `ekf.run`과 같은지 assert한다(246개 실행).
- 확장 뒤 `holdout_G5.csv`, `holdout_G5_per_set.csv`는 커밋과 같다(줄 끝 제외). 확장 전 재실행본은 `first_rerun\`.
- 기록된 거래만 쓴 H0/H1/H2는 저장된 `stage4/explore/out/arms_per_set.csv`(실측, M4)와 45개 값이 모두 일치한다.
- 실패율과 최장 중단은 1 s 격자(초 = 연속 실패 격자 수), 가장 최근 출력을 격자 시각의 기준 자세와 비교한다. 출력 시점은 필터의 RF 거래 슬롯이다. 2시그마 이탈은 헤딩만, P95와 RMSE는 필터 출력 시점에서 잰다.
- `obs_mode`: real_recorded(기록된 거래만, 누락 슬롯 제외), real_all, syn, real_range(거리만 실측), real_s(편파만 실측). 뒤의 넷은 누락 슬롯 포함.
- block은 경로 전체다. 경로마다 주행 1회이므로 seed 20개나 합성 20벌을 독립 블록으로 세면 안 된다.
- `replay_D_summary.csv`는 벌마다 seed 중앙값을 구한 뒤 벌 중앙값을 낸 것이다. 실패율은 seed에 따라 치우쳐 평균과 다르다(예: Zigzag H2 실측 중앙값 0.3%, 평균 3.0%).
