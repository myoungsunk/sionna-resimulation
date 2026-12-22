# P0 감사 결과 (2026-12-21)

감사자: 독립 읽기 전용 에이전트(새 컨텍스트). 판정: **REDIRECT** — 수치와 해시는 맞고, 문서·표 수정이 필요하다.

## 점검표

| 점검 | 결과 | 근거 |
|---|---|---|
| (a) 해시 | PASS | `P0/runs/SHA256SUMS.txt` 123개 전부 일치 |
| (b1) 899 pose / 26 sweep / ρ 상한 | PASS | 원본 CSV에서 직접 셈. 실측 6곳, 시뮬레이션 1곳 |
| (b2) 분할 5/7/14 = 170/246/483 | PASS(지적 1) | `payload/results/predictions.csv`. 물리 블록 22개, 분할을 넘는 블록 없음, 분할 간 최근접 0.279 m |
| (b3) EKF·MAP 수치와 라벨 정정 | PASS | 원 산출 파일에서 계산: DR 2.1038, MAP LoS 1.5882, MAP Full 4.8149; Huber 1.2744→0.9755는 Full 행; D9 F0 0.7014, F2 7.4900; 높이차 2.20 m / 1.568 m |
| (c) 목록 표 표본 점검 | 11개 중 10개 PASS | `yaw_source` 칸 오류 |
| (d) 빈 칸·추정 칸 | 경미한 FAIL | 지적 7 |
| (e) 증거 보존 | FAIL(공개 불완전) | 작업 파일·refs는 온전, git 프로세스 없음. 변경 범위가 보고보다 넓음(지적 2~5) |
| (f) 주장 범위 | 대체로 PASS | 지적 1, 8, 9 |

## 지적 사항 (심각도 순)

1. **통합 pose 표의 분할이 틀림.** `P0/runs/pose_levels/pose_levels_899.csv`의 `split`이 108/179/612(예전 3/5/18 sweep 분할, `forward_replay_inputs/poses.csv`에서 옴)다. 5/7/14는 `results/predictions.csv`에 있다. P5에서 그대로 쓰면 누수 위험.
2. **git 부작용이 보고보다 넓음.** 조사한 `.git` 51개 중 36개의 폴더 mtime이 오늘 15:56~15:57. `index`가 다시 써진 저장소 6개: `artifacts/EKF3_PRE_FP_PUBLISH_20261013`, `artifacts/F6_A2Y05_GITHUB_20261211/repo`, `artifacts/POL_RESEARCH_GIT_20261107`, `g1_m6_verify_20261116`, `g1_section33_verify_20261116`, OFFICE 저장소. 허용됐던 `git status`도 index를 쓴다.
3. **OFFICE 저장소 객체 저장소가 통째로 다시 묶임.** `OFFICE_CORRIDOR_TRANSFER_FIX_20261026/repo/.git/objects/pack`의 25개 파일이 모두 오늘 16:18, 10월 pack과 loose 객체 폴더 없음. `info/refs`, `objects/info/packs`, `shallow`도 오늘 써짐. reflog 3개 0바이트. `tmp_pack_4fQA1Z`, `tmp_idx_IC9fQH` 남음. HEAD·refs·작업 파일 55개는 10월 mtime. 객체 무결성은 git 없이 확인 불가.
4. **나머지 두 저장소는 보고와 일치.** `DS_X1_X2_RESULTS_COMMIT_20261026/.git`: 오늘 pack 파일 53개, `tmp_pack_MNGHVV` 4,137,287,680바이트, `gc.pid`의 pid 61212는 실행 중 아님(잔존 파일), reflog 6개 0바이트, 기존 pack 156개(5.3 GB)·refs·작업 파일 1928개는 그대로. `tmp_pack_gwFxSU`(10-26)는 P0 이전 것. `FG_V1_CONFIRM1_20261129/.git`: 오늘 pack 804개, reflog·refs 온전, 작업 파일 3907개 그대로.
5. **연구 폴더 밖의 설명 안 된 쓰기.** `meas_ffd_ekf_results/sim_pretransfer_audit_20261214/s2_runtime/registry.sqlite3-shm`, `-wal`(0바이트)이 오늘 15:56:50. 본체 DB는 12-14 그대로. P0 때문인지 확정 못 함.
6. **`yaw_source` 칸 오류.** 실제 값은 LIDAR 865, ANCHOR 25, ODOM 9.
7. **표 칸.** §3.2 RT 표 두 행에 빈 칸, MEASTRAJ pose 수 2700/1407 대 실측 표 2699/1406(1 차이)을 "같음"으로 적음, "—" 칸, `ffd_parity.json`이 `{}`.
8. **규약 주의 누락.** pose 단위 `meas_A_dbm`/`meas_B_dbm`으로는 `s_meas`가 재현되지 않는다(899행 중 99행 부호 불일치). 식은 거래 단위에서만 성립.
9. **REPRO_REPORT §1 라벨.** H3 행은 셀 RMSE의 평균, Huber 행은 합동 RMSE(합동 DR 2.4064 대 셀 평균 2.1038)인데 구분이 없음. "줄바꿈 제외 동일"은 실제로 해시 완전 동일. "차이 대부분은 L5–L6" 주장은 중앙선과 `TX0_swapped` 대응 한정임을 주장 옆에 적어야 함.
10. **해시 목록 범위.** H3 셀 CSV 42개, PNG, P0 문서 2개는 목록에 없음.

## 감사가 확인하지 않은 것

`DATA_INVENTORY.md` §4의 브랜치·커밋·깨끗함 주장과 사본 수(git 미사용), P0 스크립트 재실행, §3.2의 정지 외 범위, §6 run별 수치, §1.4 검출기 차이 RMS(0.070/0.150), H 배열 형상, FFD·CIR ZIP 내용, BLOCK_C 원시 H, Python·패키지 버전, `run_measured_ffd_ekf.py`가 유효 실행 뒤 수정됐다는 주장, 세 저장소의 객체 무결성, 깊이 2 아래의 오늘 수정 파일.

## 오케스트레이션 세션의 평가

- 수치·해시·분할·라벨 정정은 독립적으로 확인됐으므로 P0의 결론(§4c 결정의 근거)은 유지한다. 계획 변경 없음.
- 지적 1, 6~10은 P0 문서·표 수정으로 닫는다(P0 세션에 REDIRECT). 수정 후 해당 항목만 다시 본다.
- 지적 1과 8은 레인 브리프에 직접 넣어, 문서 수정을 기다리지 않고 레인을 시작한다. 레인들은 서로 다른 폴더에만 쓰고 P0 문서를 고치지 않는다.
- 지적 2~5(git 부작용)는 증거 보존 문제다. 작업 파일과 refs는 온전하나 OFFICE 저장소의 객체 무결성은 미확인이다. 임시 파일·`gc.pid` 삭제와 무결성 점검(`git fsck`) 실행 여부는 사용자 결정으로 올린다. 그때까지 아무것도 지우지 않는다.
- 감사가 확인하지 않은 §1.4 검출기 차이와 §6 run별 수치는 그 값을 처음 쓰는 레인(RT 레인, 실측 레인)이 자기 단계에서 다시 계산해 대조하도록 한다.
