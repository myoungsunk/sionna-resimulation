<!-- claude-science-folder-record: Claude Science rewrites this file after each cell until you edit it; keep your own notes in another file -->
# Claude Science log

What Claude ran in this folder and what those runs asked of Claude Science, oldest first, written by Claude Science from its records. `notebook.ipynb` beside this file holds the cells themselves with their outputs; the cell numbers here are the notebook's.
Environment prj-p-eegtnqjhrjh6-py: not built: Claude saw no package request succeed in this conversation; Python cells ran on the compute service's own Python.
Not recorded: which of your files a cell opened, and the conversation itself.
Not listed: a cell that was refused outright, such as one in a language that this machine does not have.

## Conversation 1 · 2026-12-07

```text
15:27  cell 1 · Python · 0.3 s — 측정 융합 곡선 CSV 구조 확인과 station별 s(ψ) 3-파라미터 적합
15:28  cell 2 · Python · 0.2 s — 측정 A−B를 s로 변환하고 station별 (s0, η, ψ0) 적합
15:29  cell 3 · Python · 0.6 s — 측정 station sweep으로 시뮬레이션 Fig. 3과 같은 형식의 2-패널 그림 작성 및 배치 점검
       wrote results/Fig03_meas_response.png
15:29  cell 4 · Python · 0.2 s — 패널 (b)의 station 연결선을 빼고 같은 경로로 다시 저장
       wrote results/Fig03_meas_response.png, results/Fig03_meas_station_fits.csv
15:33  cell 5 · Python · 0.9 s — 패널 (b)에 시뮬레이션의 ψ0 이동(direct path, corridor)을 추가해 같은 경로로 다시 저장
       (the kernel had been replaced before this cell: earlier variables were gone)
       wrote results/Fig03_meas_response.png
15:33  cell 6 · Python · 0.1 s — 패널 (b) 범례를 데이터와 겹치지 않는 오른쪽 아래로 옮겨 다시 저장
       wrote results/Fig03_meas_response.png
15:34  cell 7 · Python · 0.2 s — 패널 (b) 범례를 축 바깥 위쪽으로 옮겨 데이터와의 겹침을 없애고 다시 저장
       wrote results/Fig03_meas_response.png
15:37  cell 8 · Python · failed after 0.5 s — 측정 station sweep으로 식 (4)의 π-주기성, 우함수성, 고조파 구성, 감도 예측을 직접 검정
       FileNotFoundError: [Errno 2] No such file or directory: '/mnt/user-data/uploads/DATA_FUSION_20261206/run_level_offset…
       (the kernel had been replaced before this cell: earlier variables were gone)
15:41  cell 9 · Python · 1.0 s — nadir를 P012로, 포트 A를 anchor와 같은 편파로 두고 측정과 시뮬레이션(같은 편파 조합)을 …
       (the kernel had been replaced before this cell: earlier variables were gone)
       wrote results/Fig03_meas_response.png, results/Fig03_meas_station_fits.csv
15:51  cell 10 · Python · 0.4 s — 시뮬레이션을 좌우 거울상(ψ0 부호 반전)으로 두었을 때 측정과의 일치도 계산
       (the kernel had been replaced before this cell: earlier variables were gone)
16:56  cell 11 · Python · 1.3 s — 실측 station sweep의 패킷 단위 s 분산, 시도 간 반복성, 모델 잔차, heading 등가 잡음 계산
       (the kernel had been replaced before this cell: earlier variables were gone)
       wrote results/meas_pose_statistics.csv
16:57  cell 12 · Python · 0.9 s — 시뮬레이션을 좌우 거울상으로 두고 측정과 겹친 그림을 같은 경로로 다시 저장
       wrote results/Fig03_meas_response.png
17:50  cell 13 · Python · 0.6 s — station별 측정 거리로 높이차와 안테나 지연(거리 bias)을 추정하고, nadir 근처만 썼을 때의…
       (the kernel had been replaced before this cell: earlier variables were gone)
17:54  cell 14 · Python · 0.7 s — heading 0° 자세의 측정 거리만으로 높이차 1.20 m와 1.24 m에서 안테나 지연(거리 bias) 계산
       (the kernel had been replaced before this cell: earlier variables were gone)
17:57  cell 15 · Python · 0.4 s — B 포트 거리와 B−A 도착 차가 포트 전력·heading에 따라 달라지는지 확인
18:05  cell 16 · Python · 0.8 s — 높이차 1.568 m로 포트별 안테나 지연과 거리 구간별 잔차 다시 계산
       (the kernel had been replaced before this cell: earlier variables were gone)
18:09  cell 17 · Python · 1.1 s — anchor와 sweep 직선 사이의 y 오프셋을 가정했을 때 거리 잔차가 줄어드는지 계산
       (the kernel had been replaced before this cell: earlier variables were gone)
18:29  cell 18 · Python · 0.9 s — heading을 모르는 상황에서 두 포트 거리를 쓰는 규칙(강한 포트, 빠른 쪽, 전력 가중 평균 …
       (the kernel had been replaced before this cell: earlier variables were gone)
18:32  cell 19 · Python · 0.0 s — FAFB12R5 zip에서 rf_transport.py 위치와 frame 포맷 확인
18:32  cell 20 · Python · 0.0 s — nadir 0° rfb5 frame 구조 확인 (CIR slot, rx 항목)
18:33  cell 21 · Python · 0.1 s — nadir 3개 heading에서 A/B 포트 CIR을 공통 시간축으로 정렬하고 수치 요약
18:33  cell 22 · Python · 0.8 s — nadir에서 A/B 포트 CIR 공통 시간축 overlay 그림
       wrote results/Fig_cir_overlay_nadir.png
18:34  cell 23 · Python · 0.2 s — CIR overlay 그림 layout 수정 (라벨 위치, 패널 표기)
       wrote results/Fig_cir_overlay_nadir.png
18:37  cell 24 · Python · 0.4 s — station–campaign–원본 경로 대응표 확인
       (the kernel had been replaced before this cell: earlier variables were gone)
18:43  cell 25 · Python · 10 s — 11개 station의 CIR에서 P_A+P_B 합성 leading-edge 검출과 LDE 기반 range 비교용 txn 표 생성
18:44  cell 26 · Python · 9.7 s — leading-edge 검출을 왼쪽부터 첫 crossing으로 바꿔 재계산하고 estimator별 heading 의존성·거리 …
18:45  cell 27 · Python · 0.0 s — 남은 heading 의존성의 harmonic 분해 (station별 1ψ·2ψ 성분)
18:54  cell 28 · Python · 4.4 s — 포화 수준 대조와 clock offset(CI vs timestamp) 기반 range bias 가설 검정
       (the kernel had been replaced before this cell: earlier variables were gone)
18:55  cell 29 · Python · 0.7 s — rf_probes_r5.csv 구조 확인 (반복 attempt 식별용)
18:55  cell 30 · Python · 0.5 s — station 내 heading별 range bias의 반복성·공간 연속성·harmonic 구성 조사
19:02  cell 31 · Python · 0.0 s — summary.json·point.json에 clock 재계산에 필요한 값이 있는지 확인
       (the kernel had been replaced before this cell: earlier variables were gone)
19:03  cell 32 · Python · 0.8 s — CSV만으로 가능한 clock 보정 범위 평가: txn별 CI 잡음 크기와 전체 데이터의 clock offset 분포
19:11  cell 33 · Python · 0.8 s — station sweep에서 pose별 s 통계, station별 3-parameter fit, harmonic, heading 역산 오차 계산
       (the kernel had been replaced before this cell: earlier variables were gone)
19:11  cell 34 · Python · 1.1 s — station sweep으로 II장 수식을 검증하는 6-panel 그림
       wrote results/Fig_eq_verification_station_sweep.png
19:12  cell 35 · Python · 0.9 s — 수식 검증 그림 layout 수정
       wrote results/Fig_eq_verification_station_sweep.png
19:44  cell 36 · Python · 0.4 s — nadir의 A(0°)·B(90°) co-pol 전력으로 포트 이득 보정값을 구하고 fit 파라미터 변화 확인
       (the kernel had been replaced before this cell: earlier variables were gone)
19:53  cell 37 · Python · 1.6 s — s에 잡음을 주입한 heading 역산과 실제 packet 단위 역산을 감도별로 비교하는 그림
       (the kernel had been replaced before this cell: earlier variables were gone)
       wrote results/Fig_heading_error_noise_injection.png
19:58  cell 38 · Python · 1.6 s — null까지 유효한 수정 예측식을 Monte Carlo와 실측(잡음 주입, 실제 packet)에 대조
       (the kernel had been replaced before this cell: earlier variables were gone)
       wrote results/Fig_heading_error_corrected_prediction.png
19:58  cell 39 · Python · 0.9 s — 수정 예측식의 결합 차수 p를 Monte Carlo로 고르고 최종 그림 작성
       wrote results/Fig_heading_error_corrected_prediction.png
20:46  cell 40 · Python · 1.2 s — 실제 트랙·anchor 둘레로 회전한 트랙·DR 트랙에 대한 range와 s 비교 그림 (station sweep 측정 …
       (the kernel had been replaced before this cell: earlier variables were gone)
       wrote results/Fig_range_vs_s_rotation.png
20:47  cell 41 · Python · 0.4 s — 회전 불변성 그림 layout 수정 (범례·라벨 위치)
       wrote results/Fig_range_vs_s_rotation.png
20:55  cell 42 · Python · 0.4 s — station별 2-parameter(η, ψ₀) fit과 3-parameter fit의 잔차 비교, 거리별 R_ss 후보값
       (the kernel had been replaced before this cell: earlier variables were gone)
21:08  cell 43 · Python · 0.3 s — RT 결과 파일 구성과 설정, 기존 비교 요약 확인
       (the kernel had been replaced before this cell: earlier variables were gone)
21:09  cell 44 · Python · 0.0 s — RT(full, LoS)와 측정의 s 응답을 station별 3변수 fit으로 비교
21:15  cell 45 · Python · 0.3 s — 이전 일반 복도 simulation 결과 파일 구조 확인
       (the kernel had been replaced before this cell: earlier variables were gone)
21:15  cell 46 · Python · 0.8 s — 측정 대비 일치도: 새 RT(실측 map) vs 이전 일반 복도 simulation, 그리고 ψ₀ fit의 불확도
21:16  cell 47 · Python · 1.9 s — 새 RT의 채널에 측정과 같은 first-path 처리를 적용해 측정·이전 simulation과 다시 비교
21:52  cell 48 · Python · 0.4 s — station 하나를 빼고 이웃 station으로 예측: 표 보간 vs 3변수 파라미터 보간
       (the kernel had been replaced before this cell: earlier variables were gone)
22:16  cell 49 · Python · 0.8 s — Fig. 4(a): 한 station에서 ideal·practical 모델·simulation·측정을 한 그래프에
       (the kernel had been replaced before this cell: earlier variables were gone)
       wrote results/Fig04a_practical_model_station.png
```

<!--
These last lines are Claude Science's own, so that Vim and Neovim
take no words of this log for their settings.
-->
