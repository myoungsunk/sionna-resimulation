# RF 시계 맞춤 판정 FAIL의 원인 (감사 사이드 챗 c5d8, 2026-12-24, PC 기록만)

대상: 12-24 rt16(R49i, 787 s)의 route_001/clock_fit.json·timesync.jsonl, 12-22 R49g 주행들의 clock_fit.json. 코드: vendor/mode6_host/clock_sync.py (_envelope, _line_error).

## 결과
- 판정 line_error_le_5ms의 값은 max(loo_line_shift, quiet_line_vs_envelope)이다.
- rt16: loo_line_shift 18.38 ms, quiet_line_vs_envelope 0.065 ms. FAIL은 전부 loo 쪽에서 나온다.
- loo = 묶음 하나를 뺐을 때 맞춤선이 양 끝에서 움직이는 양. rt16의 묶음 14개 중 응답이 빨리 온 것(RTT 6~9 ms)은 처음, 645 s, 832 s, 끝의 4개뿐이고 이들은 선과 0~0.74 ms 안에서 맞는다. 나머지 10개는 RF 결과 전송 뒤에 줄을 서서 RTT 70~79 ms, 선보다 6.5~19 ms 늦다(late_bursts 10).
- 첫 묶음을 빼면 선의 왼쪽 끝을 받칠 빠른 묶음이 없어 늦은 묶음에 걸리고, 기울기가 999.988 → 1000.012 ns/us로 바뀌어 끝에서 약 18 ms 움직인다.
- 즉 FAIL은 "잰 오차가 7~19 ms"가 아니라 "주행 앞부분의 시각이 첫 묶음 하나에 기대고 있다"는 뜻이다. residual p50 7.1 ms는 늦게 온 묶음들의 지연이지 시계 오차가 아니다.
- 다른 주행: r02cw loo 10.8/12.8 ms, r04b 12.8/15.3 ms (모두 quiet_vs_envelope ≤0.37 ms) → FAIL. r02ccwb(364 s)는 loo 0.24 ms로 PASS. 정지로 끝난 주행(bl006, r02ccwb 정지분)은 끝의 조용한 묶음이 없어 판정 None.
- 정정: "모든 RF 주행이 FAIL"은 틀렸다. r02ccwb teach는 PASS였다.

## 확인 못 한 것
- 실제 시각 오차의 크기. 확인 가능한 점(빠른 묶음 4개)에서는 0.74 ms 이하이나, 145~645 s 사이에는 빠른 묶음이 없다.
- result_arrival_check의 기울기 차이(−4.6 ppm, 787 s에 약 3.6 ms)는 보고용 값이고 도착 지연이 섞여 있다.
- 12-22 이전 주행, 저장된 timesync.jsonl에 _stream 표시가 없어 원 판정을 바이트까지 재현하지는 않았다.
