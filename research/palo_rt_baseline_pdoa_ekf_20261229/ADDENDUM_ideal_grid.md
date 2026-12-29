# 추가분 | Loop 대 Zigzag 그림, 이상 격자 RT 확인과 분석 | 2026-12-29

`README.md`의 내용에 이어서 추가한 분석이다. `README.md`는 고치지 않았다. 기록은 `analysis_record_ideal_grid.ipynb`에 있다.

| 절 | 내용 | 결과 파일 |
|---|---|---|
| 1–2 | Loop와 Zigzag에서 DR + 거리, PDoA 필터, dual-LP의 heading 오차를 시간에 따라 비교 | `results/loop_vs_zigzag_heading_error.png` |
| 3 | 이상 격자 RT(`Ideal`, commit 68ba23e) 6개 세트의 무결성 확인, 세트별 dual-LP contrast | `results/rt_ideal_release_check.csv` |
| 4 | 이상 격자 RT의 K, heading 오차, 2 cm 간격 공간 상관, 복도와 Office의 multipath 구성 | `results/rt_ideal_per_station.csv`, `results/rt_ideal_2cm_correlation.csv` |

## 주요 결과

- Loop(1,446 s, anchor 주위 3.0바퀴)에서 PDoA 필터의 heading 오차는 마지막 20% 구간 중앙값 50.6°, dual-LP는 5.0°. Zigzag(368 s, 0.5바퀴)에서는 3.6°와 1.1°.
- 이상 격자 6개 세트의 84개 파일 hash가 일치하고 격자, 소자 간격(23.1 mm), LoS 위상이 요청과 맞는다.
- Dual-LP contrast가 LoS에서 벗어난 정도(first path / total power): 복도 0.0125 / 0.1007, 1 GHz 0.0192 / 0.0988, Office 0.0115 / 0.0181.
- Office의 multipath는 복도보다 5~7 dB 약하고, 바닥과 천장 반사가 78~81%를 차지한다. 복도는 좌·우 벽이 56~69%다.
- Dual-LP의 2ψ 모델 잔차는 복도와 Office에서 같다(구간별 0.029 / 0.098 / 0.13 / 0.145). LP 2소자 위상차의 heading 오차는 복도 1.2~4.2°, Office 0.2~1.0°.
- 2 cm 간격 상관: 1.2~1.8 m 구간에서 잔차 전체는 60 cm까지 0.99, multipath 성분만은 2 cm 0.85, 6 cm 0.18.

## 읽을 때 주의할 점

- 그림의 PDoA는 합성값의 한 가지 실현이다(무작위 5°, RT 잔차, 계통 오차 없음). `README.md`의 표는 3회의 중앙값이라 수치가 조금 다르다.
- 4절의 heading 오차는 RT 채널만의 값이다. 잡음, 수신기 오차, 위치 오차는 들어 있지 않다. 기준 모델은 두 방식 모두 station별 3-파라미터 fit이고, B와 C에서는 nadir station을 뺐다.
- "바닥·천장 반사는 heading contrast를 덜 흐린다"는 해석은 반사면 구성과 η에서 추론한 것이며 경로별 편파로 확인하지 않았다.
- 그림 셀은 분석 도구의 보조 코드를 불러 쓴다. 다른 환경에서는 그 부분을 matplotlib 설정으로 바꿔야 한다.
