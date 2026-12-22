# AWPL PC 보관 자료 (2026-12-22 업로드)

PALO AWPL 최종 검증용으로, PC에만 있던 자료를 그대로 복사해 올린 것이다. 분석은 하지 않았고, 원본은 수정하지 않았다. 로봇·Pi·앵커에는 접속하지 않았다. 모든 파일은 원본과 바이트 단위로 같다(`SHA256SUMS`, 줄바꿈 변환 없음: `.gitattributes`의 `* -text`).

## 원래 PC 경로

| 이 폴더 | 원래 PC 경로 |
|---|---|
| `01_loop_table1_source/ekf_results_20261214/` | `C:\Users\Myoungsun Kim\Obsidian Vault\03_Research\EKF\awpl\figures\ekf_results_20261214\` |
| `01_loop_table1_source/prepare.py` | `C:\Users\Myoungsun Kim\Documents\Codex\2026-12-15\cir-1-2-data-b-c2\outputs\AWPL_review_evidence\05_Loop_divergence\preparation\prepare.py` |
| `02_fusion_fafb13/LIDAR_DEGRADE_HEADING_20261221/` | `D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\run3_fafb_20261128\fusion_fafb13_20261206\LIDAR_DEGRADE_HEADING_20261221\` |
| `02_fusion_fafb13/TIME_SYNC_CHECK_20261222/` | 같은 `fusion_fafb13_20261206\TIME_SYNC_CHECK_20261222\` |
| `02_fusion_fafb13/AVG_MODE_COMPARE_AB_20261222/` | 같은 `fusion_fafb13_20261206\AVG_MODE_COMPARE_AB_20261222\` |
| `02_fusion_fafb13/LOOP_RANGE_CAUSE_20261222/` | 같은 `fusion_fafb13_20261206\LOOP_RANGE_CAUSE_20261222\` |
| `03_review_zips/AWPL_review_evidence.zip` | `C:\Users\Myoungsun Kim\Documents\Codex\2026-12-15\cir-1-2-data-b-c2\outputs\AWPL_review_evidence.zip` |
| `03_review_zips/AWPL_review_SHA256SUMS.txt` | 같은 `outputs\AWPL_review_SHA256SUMS.txt` (두 zip의 기존 해시 기록) |
| `04_lidar_mount_record/MAP_REFERENCE_R30_20261214/` | `D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\run3_fafb_20261128\fusion_fafb13_20261206\MAP_REFERENCE_R30_20261214\` |

## 1. Loop Table I 기준 원천

- `ekf_timeseries_Loop.csv` sha256 `3f20020728f0c341a679312e8035d523fd96952979cbb15b862bb115b6a7a160`.
- 어느 파일인지 정한 근거: `prepare.py` 59행이 상대경로 `AWPL\figures\ekf_results_20261214\ekf_timeseries_{name}.csv`를 읽고, 그 실행 기록(`outputs\C6_distance_20261216` 쪽 기록)에 위 Obsidian Vault 절대경로와 같은 sha256이 적혀 있다.
- `AWPL_review_evidence.zip` 안의 `01_LiDAR_reference/earlier_reference_export/ekf_timeseries_Loop.csv`도 같은 sha256이다.
- 같은 폴더의 `README.md`, `ekf_timeseries_Zigzag.csv`, `rmse_check.csv`, `rmse_per_seed.csv`도 함께 올렸다.

## 3. AWPL_review_raw.zip (GitHub 용량 초과 → Google Drive)

- 414 MB로 GitHub 파일 한도(100 MB)를 넘어 Google Drive에 올렸다.
- Drive 위치: `내 드라이브/AWPL_PC_EVIDENCE_20261222/AWPL_review_raw.zip`
- 원래 PC 경로: `C:\Users\Myoungsun Kim\Documents\Codex\2026-12-15\cir-1-2-data-b-c2\outputs\AWPL_review_raw.zip`
- sha256 `3fa06f40133c2763fe259795dd114ca01c00f53719cd09258db73da9e02df6a7` (기존 `AWPL_review_SHA256SUMS.txt` 기록과 일치)

## 4. 있으면 올리기로 한 기록

- **Zigzag 2.536° 헤딩 정렬을 처음 정한 근거 기록: PC에서 찾지 못했다.** `2.536` 값을 문서·코드(md, py, json, html, txt)에서 찾아 본 범위: `Codex\2026-12-15\cir-1-2-data-b-c2`의 `work`·`outputs`, `Codex`의 12-10·12-16·12-17·12-19·12-21 폴더, `Obsidian Vault\03_Research`, `fusion_fafb13_20261206`의 최상위 md와 EKF/R30/LiDAR 관련 폴더. 나온 것은 우연히 같은 숫자가 들어간 데이터 값뿐이었다. docx·pdf 안과 대화 기록은 찾아 보지 않았다.
- **LiDAR 장착 위치·각도 기록:** Loop·C2 주행 당시의 장착을 따로 재거나 찍은 기록은 찾지 못했다. 찾은 것은 처리에 쓴 등록값이다. `04_lidar_mount_record/MAP_REFERENCE_R30_20261214/README_KO.md` 47행에 `laser_xy −0.087, laser_yaw 0.0314`(rad, 1.80°)가 적혀 있고 40행에 그 값으로 몸체 방향을 계산한 내용이 있다. `AWPL_review_evidence.zip` 안 `01_LiDAR_reference/Loop/README.md` 45행에도 같은 등록값이 있다.

## 확인 방법

```
cd data/awpl-pc-evidence-20261222
sha256sum -c SHA256SUMS
```

`02_fusion_fafb13`의 각 폴더와 `MAP_REFERENCE_R30_20261214`에는 만들 때 넣은 자체 `SHA256SUMS`가 그대로 있다.
