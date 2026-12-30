# PALO WCL Section III 근거 점검과 원고 수정 기록 (2026-12-30)

이 폴더는 WCL 원고 Section II·III의 수치를 독립적으로 다시 계산한 결과와, 그 결과에 따라 원고 네 파일에 반영한 수정 내용을 담는다.

## 입력

원고 폴더 `03_Research/EKF/wcl/II-checks/lane30/`의 네 파일을 읽었다. 이 폴더에는 복사하지 않았다.

- `frozen_predictions.csv`: 중심선 밖 35개 정차점, 유효 자세 1,175개의 전력차 `s`와 모델 D, D′, E의 예측값
- `final_model.json`: 중심선 22곳의 계수 `c_a_b`와 위치 `knots_m`
- `pairs.csv`, `stations.csv`: 좌우 11쌍과 정차점 목록

## 무엇을 계산했는가

1. 중심선 22곳 계수의 평균으로 공통 응답(D)을, 축을 `u` 방향으로 보간해 D′의 축을 다시 만들었다.
2. 정차점마다 공통 응답을 헤딩 방향으로 옮기는 이동각 하나를 0.05° 격자에서 적합했다.
3. 이동각을 0으로 둔 예측과 중심선 축 차이 `chi_bar - chi_R5(u)`로 둔 예측의 오차를 비교했다.
4. 정차점별 전력차 RMSE를 D, D′, E로 계산하고, 앵커 양쪽(`u<0`, `u>=0`), 차선(A1, A2), 예측한 축 차이의 크기로 나눴다.
5. 좌우 쌍의 위치 불일치와 중심선 축의 위치 기울기를 구했다.

## 결과 (`results/summary_by_group.csv`)

| 구간 | 정차점 | 축 보정으로 개선 | 이동각 오차 RMS: 0 예측 | 중심선 축 예측 | 전력차 RMSE: D | D′ | E |
|---|---:|---:|---:|---:|---:|---:|---:|
| 전체 | 35 | 24 | 11.82° | 5.27° | 0.329 | 0.277 | 0.266 |
| u < 0 | 23 | 18 | 13.51° | 4.31° | 0.333 | 0.257 | 0.249 |
| u ≥ 0 (A1만) | 12 | 6 | 7.61° | 6.74° | 0.319 | 0.313 | 0.299 |
| u < 0, A1 | 12 | 10 | 12.58° | 4.76° | 0.319 | 0.268 | 0.260 |
| u < 0, A2 | 11 | 8 | 14.44° | 3.75° | 0.348 | 0.245 | 0.236 |
| 예측 축 차이 10° 이상 | 13 | 12 | 17.76° | 4.62° | 0.418 | 0.302 | 0.307 |
| 예측 축 차이 10° 미만 | 22 | 12 | 6.00° | 5.61° | 0.263 | 0.260 | 0.240 |
| 예측 축 차이 5° 미만 | 15 | 7 | 5.68° | 5.78° | 0.269 | 0.272 | 0.245 |

## 해석

- `u<0`에서는 두 차선 모두에서 중심선 축이 30 cm 옆의 응답 이동을 예측한다.
- `u>=0`에서는 예측하지 못한다(7.61° → 6.74°). 그쪽의 예측 축 차이 RMS는 6.80°로 작지 않으므로 "고칠 축 차이가 작아서"라는 설명은 맞지 않는다.
- `u>=0`의 원인은 이 자료로 가릴 수 없다. 후보는 실제 횡방향 축 변화, 그쪽 LiDAR 기준 헤딩의 오차, 차선의 횡방향 위치 변화다.
- 예측 축 차이가 10° 이상이면 13곳 중 12곳에서 개선된다. 10° 미만에서는 22곳 중 12곳이다.
- 10°는 결과를 본 뒤 정한 기준이다. 원고에는 III-C의 남은 이동각 오차 5.27°의 약 두 배라고 적었다.

## 좌우 쌍의 구성 (`results/pair_position_mismatch.csv`)

- A2는 11곳만 측정됐고 11곳 모두 쌍에 들어갔다. 쌍은 모두 `u<0`에 있다.
- 짝이 없는 A1 13곳 중 12곳은 `u>=0`이고 1곳은 `u<0`이다.
- 쌍 사이의 복도 방향 차이는 최대 4.1 cm, 반경 차이는 최대 6.5 cm다.
- 횡방향 위치는 A1이 0.22~0.34 m, A2가 −0.36~−0.31 m다.
- 중심선 축의 위치 기울기는 중앙값 13.8°/m, 최대 38.3°/m다(`results/centreline_axis_slope.csv`). 6.5 cm는 0.9°~2.5°에 해당한다.

## 원고 수정 (`manuscript_before/` → `manuscript_after/`)

`apply_edits.py`가 수정 전 문장을 정확히 찾아 바꾼다. 수정한 곳은 세 군데이고, EN 파일의 국문 대응과 KO 파일에도 같은 내용을 반영했다.

**II-A (공통 회전과 문헌 용어의 연결)**

- 수정 전: … and heading increments also remain unchanged [1]. We call (1) a common rotation …
- 수정 후: … and heading increments also remain unchanged, so the two trajectories are indistinguishable from ranges and relative motion [1]. We call (1) a common rotation …

**III-A (좌우 쌍이 선별이 아님을 명시)**

- 수정 전: The off-center set comprised 24 A1 and 11 A2 stops, including 11 lateral pairs [Fig. 2(a)].
- 수정 후: The off-center set comprised 24 A1 and 11 A2 stops. Every A2 stop was paired with the A1 stop at the same corridor position (within 4.1 cm), giving 11 lateral pairs [Fig. 2(a)].

**III-D (개선 정차점 수와 u ≥ 0 설명)**

- 수정 전: Axis calibration improved 24 of 35 stops. The reduction was larger for u<0 (0.333 to 0.257) than for u≥0 (0.319 to 0.313). The smaller gain is consistent with the smaller axis deviations in (5), although only A1 covered u≥0.
- 수정 후: Axis calibration improved 12 of the 13 stops whose predicted axis offset exceeded 10°, about twice the residual shift error in Section III-C, and 12 of the other 22. For u<0, the RMSE fell from 0.333 to 0.257 and the rms shift error from 13.51° to 4.31°. For u≥0, where only A1 was measured, the centerline axis did not predict the off-center shift (rms error 6.74° against 7.61° for zero shift), and the calibration gave no gain there (0.319 to 0.313).

revision 표기는 II를 r3 → r4, III를 r1 → r2로 올렸다.

## 반영하지 않은 것

- 모델 E를 표의 한 행과 한 문장으로 줄이고 식 (6)을 축 보간으로 단순화하는 안은 반영하지 않았다. 식 번호와 IV장 구성이 바뀌므로 결정이 필요하다.
- IEEE 조판본 PDF와 `07-WCL-III-Evidence-KO.md`는 고치지 않았다. 두 파일은 수정 전 문장을 기준으로 한다.
- Fig. 2는 다시 그리지 않았다.

## 확인하지 않은 것

- 0.603 → 0.240 (726개 대응값), 1시차 상관 0.77~0.87, 헤딩 RMSE 8.02°/4.82°/3.14°/2.94°는 다시 계산하지 않았다.
- 주행 자료에서 `u>=0` 구간의 축 보정 효과는 나눠 보지 않았다.

## 파일

- `results/per_stop_axis_calibration.csv`: 정차점 35곳의 위치, 적합 이동각, 예측 축 차이, D/D′/E의 RMSE, 개선 여부
- `results/summary_by_group.csv`: 위 표
- `results/pair_position_mismatch.csv`: 11쌍의 위치 차이
- `results/centreline_axis_slope.csv`: 인접 중심선 정차점 사이의 축 기울기
- `analysis_record_section3_audit.ipynb`: 실행한 두 셀의 코드와 출력
- `drafts/II-Common-Rotation-EN-r2.md`: Section II 재구성 초안(현재 원고 r3 이후 판의 바탕, 참고용)
- `release_manifest.json`, `SHA256SUMS`
