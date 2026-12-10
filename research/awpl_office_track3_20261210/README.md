# Office Track 3 EKF 재현 및 평가

원본 Office M0 RT 채널에 공통 하드웨어 불일치를 주입하고, Office 스윕을 사용하지 않는 복도 보정과 기준 모델을 비교했다. O01·O02·O03L의 535개 관측과 시드 10–29를 사용했다. `HW_NONE`, `HW_NOMINAL`, `HW_SEVERE`의 `DR_Legacy`와 `HW_NOMINAL`의 `DR_PostZUPT`를 포함한다. 주 평가는 **No-Go**다.

- [No-Go 분석](docs/no_go_review_ko.md)
- [성적표](results/ekf_o3_summary.csv), [짝지은 부트스트랩](results/ekf_o3_bootstrap.csv), [판정](results/ekf_go_no_go.json)
- [시드·궤적 결과 CSV.gz](results/ekf_o3_by_route.csv.gz), [무결성 진단 CSV.gz](results/ekf_integrity_diagnostics.csv)
- [사전 검증](results/ekf_parity.json), [실행 기록](results/run_info.json), [패키지 SHA-256](PACKAGE_SHA256.json)

## 결과 검산

패키지 폴더에서 아래 명령을 실행한다. Python 표준 라이브러리만 사용한다. CSV.gz는 압축을 푼 원본 CSV의 SHA-256까지 검산한다. 주 조건의 다섯 기준선 비교와 무결성 조건으로 판정을 다시 계산한다.

```text
python verify_results.py
```

사전 검증 JSON에서는 로컬 계정 및 워크스페이스 경로를 별칭으로 치환했다. 실행 기록의 해시는 원본 실행 산출물을 가리킨다. 공개 패키지 바이트는 `PACKAGE_SHA256.json`으로 확인한다. 다른 결과 CSV와 판정 JSON은 원본 바이트를 보존한다.

## EKF 재실행

`run_office_ekf_track3.py`와 `_track3_parallel_20261210/replay_seed_batches.py`는 실제 실행 소스다. 래퍼는 원래 피팅과 평가 함수를 불러 시드만 나누고, 20개 시드가 모두 모인 뒤 기존 집계 함수를 실행한다. Track 1·2 소스와 복도 3-zone 소스는 이 브랜치의 인접 연구 폴더를 참조한다. `inputs/`에는 Track 3에서 사용한 Protocol 1B 분할과 Track 2 피팅 표를 담았다.

전체 EKF 재실행에는 원래 Office 작업 폴더 구조, 검증된 Track 1 캐시, Track 2 실행 영수증, 레거시 O3 입력과 scorer, Office 채널 및 FFD 뱅크가 필요하다. [사전 검증](results/ekf_parity.json)의 입력 해시와 [상류 자료 목록](inputs/SOURCES.md)을 사용한다. 이 패키지는 평가 결과 검산을 독립 실행할 수 있고, 전체 EKF는 해당 동결 입력이 있는 환경에서 실행한다.

아래 명령은 소스를 기존 Office 작업 폴더에 두고 실행한다. Python 3.13, NumPy 2.2.4, pandas 2.2.3, SciPy 1.15.2 환경을 사용했다.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONIOENCODING = 'utf-8'
python -B -u _track3_parallel_20261210/replay_seed_batches.py office_track2_results office_track3_ekf_replay --channel-root office_m0_rf_release --jacobian-xy-step-mm 0.001 --jacobian-yaw-step-rad 1e-6
```
