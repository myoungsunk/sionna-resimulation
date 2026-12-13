# F6 인과 컷오프 배치 검토 기록 (2026-12-14)

[`f6_causal_dx_fair_stress_20261213`](../f6_causal_dx_fair_stress_20261213/README.md) 배치(커밋 [`96dc794`](https://github.com/myoungsunk/sionna-resimulation/commit/96dc794d4d2cbba9c55afea5392f649fe4d3362d))를 바탕으로 쓴 AWPL 본문 개정안과, 그 개정안을 저장소 결과와 대조한 검토를 보관한다.

## 용도

이 개정안은 현재 AWPL 원고에 넣지 않는다. 이후 **공간 전이 기반 다중경로 시스템** 작업의 출발 자료로 쓴다. 원본 배치의 파일은 하나도 바꾸지 않았고, 이 디렉터리만 새로 더했다.

## 파일

| 파일 | 내용 |
|---|---|
| [AWPL_REVISION_DRAFT_KO.md](AWPL_REVISION_DRAFT_KO.md) | 개정안 원문과 검증 타임라인. 받은 그대로 보관 |
| [REVIEW_KO.md](REVIEW_KO.md) | 원고 방침 대비 이탈, 추가 서술 분량, RF 관점 평가, 저장소 검토 |
| [verify_claims.py](verify_claims.py) | 검토에 인용한 수치를 원본 CSV·JSON에서 다시 계산. 읽기 전용 |
| [VERIFY_CLAIMS.json](VERIFY_CLAIMS.json) | 위 스크립트의 출력과 입력 SHA-256 |

## 재현

저장소 루트에서 실행한다. 표준 라이브러리만 쓴다.

```
python research/f6_causal_dx_review_20261214/verify_claims.py
```

원본 배치의 `SHA256SUMS` 85개를 먼저 확인한 뒤 수치를 계산한다. 이 스크립트는 EKF를 다시 돌리지 않는다. 원본 녹화, RT 채널 캐시, 체크포인트는 저장소에 없다.

## 다음 작업에 넘길 항목

검토에서 나온 제안이며 확정된 계획은 아니다.

1. **0°→45° 전이 결과.** 물리 파라미터 3개 모델(M3_global)의 s RMSE는 0.115(정지), 0.157(주행 좌표 합성)이고 LUT 계열은 0.28–0.33이다. 공간 전이 주장의 직접 근거이지만 RT 개루프 결과다.
2. **원거리 잔차.** A2 Far 잔차의 lag-1 상관은 약 0.97이다. 안테나 오프축 응답과 현장 다중경로의 기여는 분리되지 않았다.
3. **추정 위치 기반 게이트의 누설.** B에서는 실제 Far 패킷의 37.9%가 게이트를 통과했다. 다른 7개 녹화는 2.1–6.4%다.
4. **range-only(H1) 비교군.** 이 배치에는 없다. 같은 8개 녹화와 같은 계약으로 돌려야 편파의 기여가 분리된다.
5. **앵커 45° 회전의 실측.** RT에서 Straight3 근거리의 blind 비율은 91%에서 0%로 줄었다. 실측 자료는 없다.
