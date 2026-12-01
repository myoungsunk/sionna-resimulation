# 재현 절차 (FG-V1 검증 패키지 2026-12-01)

모든 명령은 `research/FG_V1_20261128/code`에서 실행한다. 결과 JSON은 `x` 모드로 쓰므로 같은 파일이 있으면 건너뛴다(덮어쓰지 않음).

## 0. 환경과 입력
```bash
bash setup.sh                       # native/ : FFD bank (LP_plus45/minus45_bank.npz), base.json  (커밋 안 함, ~470 MB)
python3 stage2_prep_packets.py      # packets_n/ : N1-N6 truth, B0 seed packets (커밋 안 함, .gitignore)
```
입력 파일과 sha256은 `DATA_INPUTS.md`, 전체 코드·결과 sha256은 `MANIFEST.json`.

## 1. Stage U (구조: U0 → U1 → U1A → U1A+krig)
```bash
python3 stageU_fit.py; python3 stageU1_fit.py                  # results/STAGEU_MODEL.json, STAGEU1_RANGE_BIAS.json
python3 stageU_ekf_screen.py                                   # 로컬 EKF screen
bash snowball_stageU.sh <cores> "P0 P1 P2 P4"                  # Snowball 본실행 (SNOWBALL_HANDOFF_STAGEU.md)
python3 stageU_summary.py --tag P4                             # results/STAGEU_SUMMARY_neval_B0_P4.json
```

## 2. 상관 존재 확인 (GitHub Actions)
`.github/workflows/fgv1-corr-check.yml` → `corr_check_prep.py`, `corr_check.py` → `results/corr_check/` (RECEIPT.json에 Actions run과 로컬 재현 대조).

## 3. S-all
```bash
python3 stageS_fit.py               # results/STAGES_ALL_MODEL.json
python3 stageS_screen.py SALLa --routes N1,N3,N5            # --arms U1A+krig 로 U1A+krig 대조 (ekf_screen_U1Akriga)
```

## 4. VERIFY-HC-001 (Stage V, 계획서 VERIFY_HC_PLAN.md v2)
```bash
python3 stageV_fit.py; python3 stageV_prep.py                  # STAGEV_S_LENGTHS.json, STAGEV_MIRROR.json
VARMS="S-white S-E" bash snowball_stageV.sh <cores> "P0 V0"   # 이후 "V1", (cases commit 후) "V23" — SNOWBALL_HANDOFF_VERIFY_HC.md §1b
python3 stageV_summary.py v0    # 단계별: v0 | v1 | v23 | final
python3 test_fgv_units.py           # s 상태 증강 단위시험 → results/stageV/TEST_FGV_UNITS.log
```

## 5. Stage H (시작 회전 / adaptive covariance) — 로컬 EKF, 1 run ≈ 5 s
```bash
# 모드: base | rot | adapt | rotadapt ; --dpsi off|rot|all ; --jump keep|drop ; --rs geo|kvar
python3 stageH_run.py N3 10 rot E --head-abs -10 --dpsi rot --jump drop
python3 stageH_summary.py ../results/stageH/runs OUT.md base+jdrop +jdrop
```
주의: job 목록을 `xargs -L1`로 넘길 때 줄 끝 공백이 있으면 다음 줄과 합쳐진다. `sed -i 's/ *$//'`로 지운 뒤 실행.

## 6. Stage K (kriging 분산을 s 잡음으로)
```bash
python3 stageK_calib.py             # results/STAGEK_CALIB.json (LORO 보정)
python3 stageH_run.py N3 10 base E --head-abs -10 --jump drop --rs kvar
```

## 7. Stage C (상관 처리 감사, fold 기전)
```bash
python3 stageC_audit.py             # results/STAGEC_AUDIT.json (약 90 s)
python3 stageC_mu.py N3 10 pred E --head-abs -10   # mumode: pred | truth | zero | jac
```

## 8. 패키지 색인 재생성
```bash
cd .. && python3 code/build_package.py    # package_20261201/MANIFEST.json, DATA_INPUTS.md
```
