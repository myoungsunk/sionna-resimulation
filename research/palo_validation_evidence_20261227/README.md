# PALO 검증 자료 모음 (2026-12-27 업로드)

> 주의(2026-12-27): 정책 검증의 합성 s 결과(3개 주행, 48경로), Stage 3 N2, Stage 4 각도 탐색, Stage 5 앵커 수는 s와 맞지 않는 스테이션 모델로 계산해 결론을 보류함. 재실행 중이므로 인용하지 말 것. 실측 s 결과는 해당 없음.

PC에 있던 PALO 검증 자료를 그대로 복사해 올린 것이다. 새로 계산하거나 분석한 것은 없고, 원본 폴더는 읽기만 했다. 로봇, Pi, 앵커에는 접속하지 않았다. 정책 검증의 test 경로·관측·점수는 새로 만들지 않았다.

파일은 세 곳으로 나뉜다. 어느 파일이 어디 있는지는 `manifest/MANIFEST_*.csv`에 파일마다 적혀 있다(원래 PC 경로, 크기, sha256, 위치).

| 구분 | 파일 수 | 크기 | 위치 |
|---|---:|---:|---|
| 이 브랜치에 새로 올림 | 4,131개 + 재묶음 8개 | 약 0.5 GB | 이 폴더 |
| Drive 새 폴더에 올림 | 41,034개 (tar 23개) | 6.65 GB | 소유자 Google Drive `PALO_VALIDATION_20261227_EVIDENCE` |
| 기존 브랜치에 이미 있음 | 4,339개 | 1.23 GB | 아래 "이미 올라가 있던 것" |
| 기존 Drive 폴더에 이미 있음 | 11,350개 | 10.67 GB | 아래 "이미 올라가 있던 것" |
| 보안 때문에 올리지 않음 | 306개 + 묶음 안 71개 | 64 MB | `manifest/NOT_UPLOADED_SECURITY.csv` |
| 그 밖에 올리지 않음 | 10,773개와 폴더 24곳 | 1.2 GB 이상 | `manifest/NOT_UPLOADED_FOLDERS.csv` |

## 폴더와 원래 PC 경로

| 이 폴더 | 원래 PC 경로 |
|---|---|
| `palo_revalidation_20261224/` | `D:\SLAM_bot\research\palo_revalidation_20261224\` |
| `palo_policy_validation_20261224/` | `D:\SLAM_bot\research\palo_policy_validation_20261224\` |
| `PALO_validation/` | `D:\SLAM_bot\PALO_validation\` (Stage 0~6, ffd2) |
| `field_0deg_R49I_20261224/R49I_FIELD_20261224/` | `D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\run3_fafb_20261128\fusion_fafb13_20261206\R49I_FIELD_20261224\` |
| `field_0deg_R49I_20261224/R49I_AUDIT_20261224/` | 같은 `fusion_fafb13_20261206\R49I_AUDIT_20261224\` |
| `field_0deg_R49I_20261224/EXP_A_LF_TRIAL_20261224/` | 같은 `fusion_fafb13_20261206\EXP_A_LF_TRIAL_20261224\` (LF 경로 그림) |
| `field_0deg_R49I_20261224/EXP_A_TRIALS_20261224/LR/` | 같은 `fusion_fafb13_20261206\EXP_A_TRIALS_20261224\LR\` (LR 경로 그림) |

폴더 안의 상대 경로는 원본과 같다. 이 브랜치의 폴더는 원본 폴더의 일부만 담고 있다. 나머지는 Drive 묶음이나 기존 브랜치에 있으므로, 폴더 전체를 되살리려면 manifest를 따라 모아야 한다.

## 브랜치와 Drive로 나눈 기준

- 이 브랜치: 보고서, 계획, 스크립트, 그림, 작은 결과 파일.
- Drive: 한 덩어리가 60 MB를 넘거나 파일이 1,500개를 넘는 하위 폴더(예: `dev48/rt`, `stage2/post`)의 자료 파일, 그리고 25 MB를 넘는 파일. 그런 폴더에서도 문서·스크립트·그림은 이 브랜치에 두었다.
- Git LFS는 쓰지 않았다.

## Drive 새 폴더 `PALO_VALIDATION_20261227_EVIDENCE`

tar 23개(압축 없음)다. tar 이름은 `폴더__하위폴더__하위폴더.tar`이고, 안의 경로는 이 브랜치의 폴더 구조와 같다(예: `palo_policy_validation_20261224/dev48/rt/...`).

- tar별 크기와 sha256: `manifest/DRIVE_TARS.csv`, `manifest/DRIVE_TAR_SHA256SUMS` (Drive 폴더의 `TAR_SHA256SUMS`와 같다)
- tar 안 파일별 sha256: Drive 폴더의 `<tar 이름>.members.sha256`
- 내용이 같은 20 MB 이상 파일 19개(1.58 GB)는 한 번만 넣었다. manifest에서 "같은 내용의 다른 경로로 한 번만 올림"으로 표시했고 실제로 들어 있는 경로를 적었다.

주요 묶음: `palo_policy_validation_20261224__dev48__{rt,obs,new,scores,work}.tar`(dev48), `palo_revalidation_20261224__out__{A,B,D,07}.tar`, `palo_revalidation_20261224__inputs__{gen,round9,timing}.tar`, `PALO_validation__stage{1,3}__cache.tar`, `PALO_validation__stage2__post.tar`, `PALO_validation__ffd2__run{1,2,3,4,7_causes}.tar`.

## 이미 올라가 있던 것 (다시 올리지 않음)

파일 내용의 해시로 대조했다. GitHub은 이 저장소의 모든 브랜치(336개)의 파일 해시와, Drive는 PC에 남아 있는 tar 사본의 해시와 그 안 파일의 해시와 견주었다. PC의 tar 10개는 Drive 폴더에 적힌 `TAR_SHA256SUMS`와 모두 일치했다.

| 위치 | 같은 파일 수 |
|---|---:|
| Drive `PALO_VALIDATION_20261222_LOOP_RT_TRACE` (`loop_trace.tar`, `loop_trace_rot.tar`) | 6,615 |
| Drive `PALO_VALIDATION_20261222_STAGE5_MULTI_ANCHOR_TRACE` (`C0.tar`~`C7.tar`) | 4,735 |
| 브랜치 `analysis/palo-validation-20261222` (`research/palo_validation_20261222/`) | 2,607 |
| 브랜치 `analysis/awpl-c6-range-error-20261217` | 534 |
| 브랜치 `claude/project-thread-goeicc` | 524 |
| 그 밖의 브랜치 17개 (`data/r30-map-reference-20261214`, `claude/project-thread-25c1mz`, `data/b-c2-r13-20261211`, `claude/project-thread-9nxcuw` 등) | 674 |

파일마다 어느 브랜치의 어느 경로와 같은지는 manifest의 `location` 열에 있다. 같은 내용이 여러 브랜치에 있으면 한 곳만 적었다.

## 0° 주행 기록 (LF, LR)

`field_0deg_R49I_20261224/R49I_FIELD_20261224/tars_without_ip_files/`에 있다.

- 원본 `tars\run_*.tar.gz` 8개 가운데 4개(`run_lf2`, `run_lr1`, `run_lf1_crash`, `run_rt16`)는 안에 IP 주소가 적힌 파일이 있어 원본 묶음을 그대로 올리지 않았다. 그 파일만 빼고 다시 묶은 `run_*.noip.tar.gz`를 올렸다. 나머지 4개는 뺀 파일이 없지만 같은 방식으로 다시 묶었으므로 원본 tar.gz와 묶음 해시는 다르다.
- 뺀 파일은 `run_*.omitted.csv`에 있다. `run_lf2`와 `run_lr1`에서 각각 19개다: 요청·사전 점검 json, `collection.log`, `rf_stream/worker.log`, `session.json`, 그리고 같은 폴더를 다시 묶어 둔 `F6_FIELD_EXECUTE_RETURN.tar.gz`와 `F6_FIELD_CHECK_RETURN.tar.gz`.
- 남긴 파일의 sha256은 `run_*.members.sha256`에 있다. 남긴 파일의 내용은 원본과 같다.
- 원본 tar.gz의 해시는 `R49I_FIELD_20261224/tars/SHA256SUMS`에 그대로 있다.
- 완주한 기록은 `run_lf2`(LF)와 `run_lr1`(LR)이다. `run_lf1_crash`는 중단된 첫 LF 시도, `run_ret_*`는 P01 복귀, `run_rt16`와 `run_free_trial1`은 같은 날 앞선 시험이다.
- 감사 기록은 `R49I_AUDIT_20261224/`(R49i 후보 감사, ACCEPT)이다.

## 올리지 않은 것

보안 (`manifest/NOT_UPLOADED_SECURITY.csv`, 값은 적지 않고 경로와 이유만 적음):

- IP 주소가 든 파일 306개. `palo_revalidation_20261224\inputs\timing\F6_RUN3_FAFB12R5_ND_20261204T072922Z\` 아래 304개, `R49I_FIELD_20261224\lf1.log`, `R49I_FIELD_20261224\F6_R49I_PC_SOURCE.zip`(zip 안 파일에 있음).
- 주행 기록 tar.gz 안에서 뺀 파일 71개(위 참고).
- 비밀번호, 토큰, 개인 키는 발견되지 않았다. 비공개·NDA 표시는 외부 라이브러리의 라이선스 문구에서만 나왔고, 그 라이브러리 폴더는 아래 이유로 올리지 않았다.
- IP로 본 것은 사설 대역과 100.64.0.0/10 대역이다. `127.0.0.1`, 문서용 예시 주소 `192.0.2.x`, 버전 번호처럼 생긴 숫자는 주소로 보지 않았다.

그 밖 (`manifest/NOT_UPLOADED_FOLDERS.csv`):

- `wt_*` 작업 사본 7개, 가상환경 4개, `.git` 6개, `__pycache__`.
- 외부 라이브러리 사본: `PALO_validation\stage3\pylib`(numba, llvmlite), `PALO_validation\stage4\kitcheck\env312`(numpy, scipy, pandas 등).
- `PALO_validation\_upload`, `_upload_pending_traces`: 12월 22일 업로드 때의 준비 사본.
- `R49I_FIELD_20261224\x`: tar.gz를 PC에서 풀어 둔 사본.
- 진행 중인 ZF·ZR 기록: `R49I_FIELD_20261224\zf1.*`, `anchor_probe_i10_pre_zf.log`, `EXP_A_TRIALS_20261224\ZF`, `ZR`.
- `palo_revalidation_20261224\repo`: 저장소 클론이고 `.git`뿐이다.
- 희소 보정 자료는 다른 작업에서 올리므로 찾지 않았다.

## 확인 방법

```
cd research/palo_validation_evidence_20261227
sha256sum -c SHA256SUMS
```

`SHA256SUMS`는 이 폴더의 모든 파일을 담는다. 줄바꿈 변환 없이 올렸다. 자료 안에 원본 저장소의 `.gitattributes`가 들어 있는 폴더가 있어, 내려받는 쪽 Git 설정에 따라 줄바꿈이 바뀔 수 있다. 해시가 다르면 `git config core.autocrlf false`로 다시 받는다.

## 한계

- 보안 검사는 글자로 읽을 수 있는 파일과 zip·tar.gz·gz 안을 대상으로 했다. `.npz`, `.npy`, `.png`, `.pdf` 안은 검사하지 않았다. 이미 Drive에 있던 tar 10개는 다시 검사하지 않았다.
- 보고서와 스크립트 안의 경로는 실행한 PC의 절대 경로다.
- 이 브랜치는 `main`과 이력이 이어지지 않는 독립 브랜치다.

## 추가: 이번 주(12월 21~27일)의 다른 검증·감사 (`week_20261221_27/`)

같은 날 범위를 넓혀 추가했다. 원래 PC 경로는 `D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\run3_fafb_20261128\fusion_fafb13_20261206\<폴더>`이고, 파일별 위치는 `manifest/MANIFEST_week_20261221_27.csv`에 있다.

새로 올린 것(89개, 약 2 MB, `week_20261221_27/fusion_fafb13_20261206/` 아래):
`LIDAR_FDE_DUALLP_20261221`, `R49F_RF_ROUTE_PLOT_20261221`, `R49G_P01ALIGN_CAUSE_20261222`, `R49G_R02CCW_STOP_CAUSE_20261222`, `R49G_T03010_STOP_CAUSE_20261222`, `R49H_AUDIT_20261222`, `R49H_ROTATION_STALL_CAUSE_20261224`, `R49I_CLOCK_FAIL_CAUSE_20261224`, `CMD_STALL_CAUSE_WORK_20261224`, `R49J_AUDIT_20261224`, `FREE_ROUTE_R49J_AUDIT_20261225`. `R49I_AUDIT_20261224`와 `EXP_A_*`는 위 `field_0deg_R49I_20261224/`에 있다.

바뀐 것이 없어 다시 올리지 않은 것:
- `LIDAR_DEGRADE_HEADING_20261221`, `TIME_SYNC_CHECK_20261222`, `AVG_MODE_COMPARE_AB_20261222`, `LOOP_RANGE_CAUSE_20261222`: 363개 모두 브랜치 `claude/awpl-pc-evidence-20261222`와 같다.
- `D:\SLAM_bot\research\pol_heading_causal_20261221`: 20,772개 모두 이미 있다(대부분 브랜치 `analysis/pol-heading-causal-20261221`). 271 MB인 `P0/runs/huber_rf_full/RF_COMPONENT_TRACE.csv.gz`는 그 브랜치의 `large_file_parts/`에 조각 3개로 있고, 이어 붙인 해시가 PC 파일과 같다.
- 이 추가분에서 IP 주소, 비밀번호, 토큰, 키, 비공개 표시는 나오지 않았다.

검증이 아니라서 올리지 않은 같은 주의 폴더:
- 설계·방향 문서: `DRIVE_MODES_DESIGN_20261224`, `MANUAL_DRIVE_DESIGN_20261224`, `KEEP_GOING_DIRECTION_20261224`, `MAP_DRAW_DIRECTION_20261224`, `ROUGH_TRAJECTORY_DIRECTION_20261224`.
- 주행 소프트웨어 수정 작업: `R49H_LINE_END_TAPER_WORK_20261222`, `R49I_GC_BEFORE_ARM_WORK_20261224`, `R49J_FREE_REAIM_WORK_20261224`, `FREE_ROUTE_R49J_20261225`, `FREE_ROUTE_RF_20261224`, `FREE_ROUTE_V4_PREP_20261224`, `FREE_ROUTE_V4_R49I_20261224`, `DRAW_ROUTE_20261224`, `DRAW_ROUTE_STUCK_20261224`, `DRAW_ROUTE_PIECE07_20261225`.
- 다른 주행 원자료: `R49G_FIELD_20261222`(2.8 GB), `R49H_FIELD_20261222`(0.5 GB). 요청 범위(검증·감사 폴더)에 없어 열어 보지 않았다.
- 이번 주 클라우드 분석은 `claude/project-thread-*` 브랜치에 이미 있다고 하여 다시 올리지 않았다.

## 추가: 12월 22일 주행 원자료 R49G·R49H (Drive)

원래 PC 경로는 `D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127\run3_fafb_20261128\fusion_fafb13_20261206\R49G_FIELD_20261222`와 `...\R49H_FIELD_20261222`이다. Drive 폴더 `PALO_VALIDATION_20261227_EVIDENCE`에 24개(약 1.05 GB)를 더 올렸다. 파일별 위치와 해시는 `manifest/MANIFEST_field_20261222_R49G_R49H.csv`에 있다.

- `tars\*.tar.gz` 22개는 12월 24일 기록과 같은 방식으로, IP 주소가 든 파일을 빼고 다시 묶어 `<폴더>__<이름>.noip.tar.gz`로 올렸다. 남긴 파일은 원본 tar.gz 안의 내용과 sha256이 같다. 남긴 파일의 해시는 `week_20261221_27/fusion_fafb13_20261206/<폴더>/<이름>.members.sha256`, 뺀 파일은 같은 곳의 `<이름>.omitted.csv`에 있다. 뺀 파일은 모두 330개이고, `moves_*`와 `p01align_fail`에는 뺄 것이 없었다.
- 그 밖의 파일 129개는 `<폴더>__files.tar` 두 개에 있다. 9개는 기존 브랜치에 이미 있어 다시 올리지 않았다.
- 올리지 않은 것: `F6_R49G_PC_SOURCE.zip`, `F6_R49H_PC_SOURCE.zip`, 두 폴더의 `bloop\b_loop3_s006.json`·`s010`·`s020`(모두 IP 주소가 들어 있음), 그리고 `x\`(tar.gz를 PC에서 풀어 둔 사본). 목록은 `manifest/NOT_UPLOADED_SECURITY.csv`에 더했다.
- 비밀번호, 토큰, 키 형식은 나오지 않았다.
