# Office Track 3B 유색 잡음 EKF 평가

동결된 Track 2 Protocol 1B 관측모델에 공간 Gauss–Markov 상태 증강, 온라인 Bartlett 분산 보정, 거리 트리거 분산 보정을 적용했다. O01·O02·O03L의 535개 관측으로 하드웨어 3종, DR 2종 및 시드 10–29를 평가했다. **주력 정책 `C_GM5_default`의 정확도 판정은 No-Go**다.

- [평가와 No-Go 분석](docs/track3b_evaluation_ko.md)
- [검증 및 판정](results/track3b_parity.json), [조건별 집계](results/track3b_summary.csv), [짝지은 부트스트랩](results/track3b_bootstrap.csv)
- [전체 시드·궤적 결과 CSV.gz](results/track3b_by_route.csv.gz), [잔차·혁신 진단 CSV.gz](results/track3b_bs_diagnostics.csv.gz)
- [실행 코드](run_office_ekf_track3b_colored.py), [패키지 해시](PACKAGE_SHA256.json)

## 게시 결과 검산

```text
python verify_results.py
```

Python 표준 라이브러리로 패키지와 원래 CSV 해시, 실행 코드 해시, 20개 시드의 완전성, RMSE·gross 및 Go/No-Go를 확인한다. CSV.gz의 압축 해제 바이트는 원래 CSV와 같다. 공개 검증 JSON은 로컬 계정과 작업 경로를 별칭으로 치환했다. 최초 실행 JSON의 SHA-256도 패키지 매니페스트에 기록했다.

## 전체 EKF 재실행

소스는 평가에 사용한 원본과 동일하다. 기존 Office 작업 폴더에 이 스크립트를 두고, 그 폴더의 동결 Track 1·2 모델 및 원래 Track 3 결과를 사용한다. `--track3-reference`에는 `run_info.json`, `ekf_parity.json`, `ekf_o3_by_route.csv`를 가진 원본 Track 3 실행 폴더를 지정한다. 전체 EKF는 Office 레거시 O3 입력과 모델 캐시가 갖춰진 환경에서 실행한다.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONIOENCODING = 'utf-8'
python -B -u run_office_ekf_track3b_colored.py office_track2_results office_track3b_colored_replay --channel-root office_m0_rf_release --track3-reference office_track3_ekf_results_m0_full_20261210_v2
```

원본 M0 채널 3개는 [기존 공개 릴리스](https://github.com/myoungsunk/sionna-resimulation/releases/tag/office-m0-rf-20261026-complete)를 사용한다. 파일별 SHA-256과 O03L 추출 범위는 [Track 3 입력 출처](../awpl_office_track3_20261210/inputs/SOURCES.md)에 있다. [Track 3 평가 패키지](../awpl_office_track3_20261210)와 [Track 2 관측모델](../awpl_office_track2_20261210)에서 상류 자료를 확인할 수 있다.
