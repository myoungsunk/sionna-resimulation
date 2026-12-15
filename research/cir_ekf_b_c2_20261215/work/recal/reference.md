# 수신 레벨 기준 FP 재보정: 9개 station 확인 (2026-12-13)

기준 commit `fd350ad`. 이 폴더만 추가했다. raw 데이터(`tag_raw.rfb5`, bench zip)는 들어 있지 않다.
실행 절차와 판단 기준은 상위 폴더의 `HANDOVER_RX_LEVEL_RECAL_FILTER_RERUN_20261213.md`에 있다.

## 파일

| 파일 | 내용 |
|---|---|
| `rx_indexed_correction.json` | 보정 식과 파라미터 |
| `fit_bench_curves.py` → `out_bench/` | bench 전력 sweep에서 곡선 fit. `bench_medians.csv`(입력), `bench_curve_fits.csv`(top slope 20조합) |
| `extract_station_records.py` | station 하나의 `tag_raw.rfb5`들을 읽어 수신별 표(`<station>.pkl`)로 저장 |
| `nine_station_eval.py` → `nine_station_results.csv` | 9개 station × 보정 14종의 cos 2ψ fit |
| `nine_station_summary.csv` | 보정별 9개 station 요약 |

`nine_station_results.csv`는 PC 쪽 shell에서 원본을 읽어 만든 그대로다(md5 `f1d0a295a744caae89bf5bf23e205ff2`). 스크립트 두 개도 그때 실행한 파일과 md5가 같다.

곡선 이름: `current` = 기존 보정, `raw_fp` = 보정 없음, `rxidx_<sr>_<sf>` = 수신 레벨 기준 보정, `rxonly_<sr>` = 복원한 전체 수신 전력만으로 만든 s.
인계서의 PRIMARY = `rxidx_0.05_0.05`, SENS = `rxidx_0.3_0.2`.

## 재현에 필요한 세부 규칙

**수신 선택** (`extract_station_records.py`)
- `"event":"RESULT"` JSON의 `rx[]`에서 `type != "POLL"`, `received != false`, `fp_dbm_uncorrected`와 `rx_dbm_uncorrected`가 있는 것만 쓴다.
- 포트: `ctrl == 1`이면 A, 아니면 B.
- 값은 0.01 dB로 반올림해 저장한다.
- pose마다 `point_0001/attempt_01`을 쓴다(목록의 모든 pose가 이 경로였다).

**`_R2` 처리**
- rf_dir 이름에 `_R2`가 붙은 재측정 pose는 제외하고 원래 pose만 썼다. `station_sweep_points.csv`가 어느 쪽을 골랐는지는 확인하지 않았다. 9개 station 중 해당하는 것은 `campaign_p013/P001`의 `P015_R2` 하나다.

**포트 평균과 s**
- 거래가 성공(`ok`)한 것만 쓴다.
- 수신마다 보정을 적용한 뒤, 거래별·포트별로 dB 값을 산술평균한다(ABA면 A는 A1·A2 평균, B는 1건. BAB면 반대).
- D = A − B, s = tanh(D·ln10/20).
- pose의 s는 거래별 s의 평균이고, 거래 15개 이상인 pose만 남긴다.

**yaw 생성**
- 실제 yaw 표를 쓰지 않았다. station별로 `station_sweep_points.csv`의 rf_dir P001과 P036의 `psi_deg`만 넣고, P0kk의 yaw = ψ(P001) + (kk − 1)·(ψ(P036) − ψ(P001))/35로 두었다.
- 실제 yaw와 2° 이내로 다르다. 실제 yaw로 다시 계산하면 η가 조금 달라질 수 있다.

**cos 2ψ fit과 부호가 있는 6ψ 성분**
- s = c0 + a·cos 2ψ + b·sin 2ψ를 최소제곱으로 fit한다. η = √(a² + b²), φ = atan2(b, a), ψ0 = φ/2. `fit_rms`는 이 fit의 잔차다.
- 6ψ 성분은 [1, cos 2ψ, sin 2ψ, cos 6ψ, sin 6ψ]로 다시 fit한 뒤의 계수 (p, q)로 구한다.
- `h6_signed` = p·cos 3φ + q·sin 3φ. 기본파와 같은 위상인 성분이다. 양수면 곡선이 뾰족하고(덜 펴짐), 음수면 평평하다(과하게 펴짐).
- `h6_amp` = √(p² + q²).

**요약 통계** (`nine_station_summary.csv`)
- `eta_std`는 모집단 표준편차(ddof = 0), `h6_abs_mean`은 |h6_signed|의 평균, `rms_mean`은 `fit_rms`의 평균이다.

## 실행 방법

```
# 1) bench 곡선 (bench zip을 in3, in4, in5로 풀어 둔 폴더)
python fit_bench_curves.py <bench dir> out_bench

# 2) station 수신 표. idx.txt는 files.txt에서 만든다
grep "tag_raw.rfb5" files.txt | grep -v superseded \
  | awk -F/ '{print $1"/"$2" "$7" "$9" "$10" "$11}' | sort \
  | awk '{k=$1" "$2; r[k]=$3" "$4" "$5} END{for(k in r) print k, r[k]}' | sort > idx.txt
python extract_station_records.py campaign_p012 P001 3600     # <campaign> <station> <시간 예산 s>, 이어서 실행 가능

# 3) 9개 station 평가 (pkl이 있는 폴더에서)
python nine_station_eval.py > nine_station_results.csv
```

`extract_station_records.py`의 원본 경로(`~/mnt/pi_rf_retrieval_P001_P024_20261206`)는 실행 환경에 맞게 바꾼다. 끝에서 만드는 `.b64` 파일은 전송용이었고 쓰지 않았다.

## 확인된 것과 한계

- 기존 pipeline 재현: nadir station(campaign_p012/P001) 36 pose에서 `current`로 만든 s가 `s_meas`와 일치했다(최대 차이 1.8×10⁻⁶. 처음에 0.0으로 적은 것은 소수점 셋째 자리로 반올림한 값이었다). 코드는 `earlier_checks/nadir_fp_indexed_recal.py`에 있다.
- 나머지 17개 station과 주행 데이터는 처리하지 않았다.
- bench 송신 단계는 명목 2 dB로 가정했다.
- nadir의 raw 전체 수신 전력이 bench 최대값보다 0.7 dB 위라 그 구간은 외삽이다.

## earlier_checks/ — 수신 레벨 기준 보정에 이르기 전의 확인

| 파일 | 내용 |
|---|---|
| `bench_fp_recompute.py` → `bench_fp_recompute.csv` | bench에서 칩 FP와 raw CIR 재계산값 비교. 재계산해도 0.5 dB 이내로 같이 눌린다 |
| `sweep_compression_fit.py` → `sweep_compression_fit.csv` | 게시된 `s_meas`에 station별 압축 지수 g를 fit. \|dx\| < 0.4 m 4개 station에서 g = 0.42–0.53 |
| `nadir_fp_indexed_recal.py` → `nadir_recal_sensitivity.csv` | nadir station에서 `s_meas` 재현, 그리고 raw FP만으로 역보정한 시도. 결과가 가정한 위쪽 기울기에 좌우되어 채택하지 않았다 |

세 스크립트는 notebook cell에서 옮겨 적은 뒤 다시 실행해, 작업 당시의 CSV와 같은 값이 나오는 것을 확인했다(최대 차이 0, 0, 1×10⁻⁴).
