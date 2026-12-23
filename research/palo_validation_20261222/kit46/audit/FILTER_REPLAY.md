# Stage 3 필터 재생 감사

아래 스크립트는 읽기 전용인 원본 체크아웃을 입력으로 사용하고 현재 폴더에 CSV를 쓴다. 원본 코드를 실행하므로 신뢰하는 체크아웃을 사용한다. Python 3.11 이상과 NumPy, pandas가 필요하다. Ma 검사는 Unix의 fork를 사용한다. 파일은 이 폴더에서 실행한다.

- V는 myoungsunk/sionna-resimulation의 커밋 b681987 안에서 research/palo_validation_20261222를 가리킨다. V 아래 stage2/post/out/{loop,bz}/obs.npz 및 stage3/out의 CSV들이 필요하다.
- A는 동일 저장소의 claude/project-thread-25c1mz에서 research/awpl_heading_rmse_vs_axes_20261221을 가리킨다. 출처 고정은 V/stage3/out/input_sha256.txt의 해시 여섯 개로 한다. 텍스트 세 개는 CRLF 변환 후 대조한다. 바이너리 입력 세 개는 원본 바이트를 쓴다.
- B는 C6 바깥 supplementary_inputs/B.npz에 있으므로 임시 경로에 복사하고 B 경로 등록만 추가한다. 원본 체크아웃을 수정하지 않는다.

```bash
python -B f0_replay.py "$V" "$A"
python -B check_receipt.py "$A"
python -B timing_rescore.py "$A" 2
python -B ma_replay.py "$V" "$A" 4 stress
python -B diagnostic.py
```

## 결과 파일

- f0_replay.csv에서 경로 세 개 × 원본 H0, H1, H2를 seed 10~29로 재실행했다. 원본 H2는 M0·N2의 0°에 대응한다. 출력된 차이는 seeds_f2.csv를 기준으로 seed별 절대 차이의 최댓값이다. gate는 갱신 수용 여부를 순서대로 해시한 값이다.
- timing.csv에서 RF 표본의 시각과 필터가 전파된 odometry 시각 차이 및 두 시각의 기준 헤딩 차이를 확인할 수 있다. timing_rescore.csv에서는 기존 상태를 고정한 채 기준 궤적의 평가 시각만 바꾸었다. RF 갱신 시각 자체를 바로잡은 실험으로 해석하면 안 된다.
- support.csv에서는 epoch_match.csv의 시각과 trace 파일명을 원본 입력과 대조한 뒤 obs.npz의 첫 경로 전력차, 측정 s 및 N1 난수로 N1과 N2 시나리오를 다시 구성했다. outside_n은 정규화 전력차 범위 밖의 개수다. 같은 관측을 사용하는 모델 및 초기값 seed는 중복 집계하지 않는다. 각도별 관측은 독립 시행으로 간주할 수 없다.
- ma_replay.csv는 원본 C6의 입력 X를 위의 재구성 관측으로 바꾸고 저장된 ma_stations22.csv와 ψ+γ를 적용한다. plain은 업로드된 실험과의 수치 대조이고 clip은 s를 [−1,1]로 자른 사후 민감도 실험이다. clip의 max_dL 및 max_dp는 원래 자르지 않은 출력과의 차이다. 단순 절단은 평균과 분산을 함께 바꾸므로 새로운 물리적 수신기 모델이나 대체 검증 결과로 쓰지 않는다. 다시 생성하지 않은 입력은 RT trace, 방사 패턴, 스테이션 모델 계수, epoch_match.csv의 trace 파일 대응 정보다. Mb 필터는 이 재생에서 제외했다.
- receipt_check.csv는 A/results/receipt.json의 헤딩 RMSE 중앙값, 관측 시점 수, 게이트 해시를 원본 재실행 결과와 비교한다.
- clip_diagnostic.csv의 D는 각도 0°의 중앙값에서 후보 각도의 중앙값을 뺀 값이다. D_clip과의 부호 역전을 점검한다. 부호 비교에 통계적 유의성이나 최소 효과 크기 기준은 적용하지 않았다.
