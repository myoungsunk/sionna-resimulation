# PALO · 주행 상태별 편파 관측 선택

우선 PALO-policy-validation.md 01–05쪽과 evidence/paired_overview.csv를 읽는다. PDF 06쪽에는 dev00 제자리 회전 쌍의 헤딩 곡선을 함께 그렸다. 같은 측정에서 s를 한 번만 사용하거나 생략한다. RF 장착 방향, 송수신 순서 또는 로봇을 변경하지 않는다.

## 1. 준비와 완료 범위

이 키트에서 실행해 본 범위는 다음과 같다.

- C6 실측 3개 × 7방법과 경로별 이동 대조 3종 × 20회. 동일한 초기값 10–29를 적용했다. evidence 아래에 표와 점검 결과를 넣었다.
- 개발 48개 및 검정 192개의 운동·기준·거래 시각과 RT 입력 자세를 생성해 점검했다. plans/dev.csv 및 test.csv의 행은 경로 1개다. 검정용 관측이나 검정 점수는 생성하지 않았다.
- 개발 48개 전체에서 동일 모델에 독립 잡음을 더한 간이 관측 1벌로 재생하고 example/toy_dev_aggregate.csv에 집계했다. example/toy_dev00_summary.csv는 첫 블록 8종이다. example/{input.npz,poses.csv,toy.npz}는 dev00_P45F의 예다.
- bridge.py는 임시로 만든 CSV·GZ를 사용해 열 정렬·네 조합·거래 오류 감지를 점검했다. 실제 Stage 4A 캐시 전량을 변환한 결과는 포함하지 않았다. 기존 비교군 커널, 실측 원본, Stage 4A 설치 환경, RT 서버, 장면, FFD, trace는 별도 원본을 이용한다.
- 새 전파 시뮬레이션, 자세 고정 잔차 모델, 포트별 시차 모형, 1·5·10초 분기 필터, P8b 추가 주행, 실시간 구동은 후속 항목이다. 기존 정식 시뮬레이션 수치는 Stage 4A 보고서를 인용한 것이다.

키트의 공통 도구는 Python 3.9 이상과 NumPy가 필요하다. 시험 환경은 Python 3.9와 NumPy 2.0이다. RT와 기존 생성기 실행에는 원래 프로젝트의 별도 환경이 필요하다. 아래 명령은 압축을 푼 폴더에서 시작한다. 출력 폴더는 새 이름을 사용한다.

```sh
shasum -a 256 -c SHA256SUMS
python3 -B check_kit.py
python3 -B report.py reproduced_overview.csv
```

## 2. 기존 자료를 재생한다

- [비교 원본 7a82dd8d](https://github.com/myoungsunk/sionna-resimulation/tree/7a82dd8df6574fa56567021a51cb35a731ef5f0e/research/awpl_dlp_vs_anchors_20261221)의 하위 code/kernel_multi.py, c6_snapshot/coefficients.json, c6_snapshot/calibration/stations_22.csv와 c6_snapshot/inputs/{Loop,Zigzag}.npz가 필요하다.
- [추가 입력 4d93b472](https://github.com/myoungsunk/sionna-resimulation/tree/4d93b47201df945dcc59dcb9d58b0a3c440e5b20/research/awpl_heading_rmse_vs_axes_20261221)의 supplementary_inputs/B.npz를 사용한다.
- 두 커밋을 별도 체크아웃한다. 원본 폴더를 직접 수정하지 않는다. prepare.py는 여섯 파일의 해시가 일치할 때만 키트에 복사한다. 이미 해시가 일치하는 전체 파일을 가진 폴더가 있다면 SRC를 해당 폴더로 지정해도 된다.

```sh
python3 -B prepare.py "$COMPARISON" "$AXES"
SRC="$PWD"
for r in Loop B Zigzag
do
  python3 -B policy_replay.py "$SRC/c6_snapshot/inputs/$r.npz" --source "$SRC" --out "replay/$r" --shifts 20
done
```

- C6의 원본 세 파일은 메모리에 읽기 전 해시를 다시 확인한다. 원래 거리·편파 갱신 순서를 유지한다. H0와 H1을 포함한 7개 방법은 처음부터 독립적으로 실행한다. 기존 세 주행 결과를 고정 시드별로 이전 재생과 대조했다.
- fixed_cells.csv는 실측 fixed 정책의 유효한 s를 D·T로 나눈 뒤 각 시드와 거래를 합쳐 계산한다. attempt_per_seed, usable_per_seed는 시드당 평균이다. 즉시 효과는 원래 NIS를 통과하고 기준이 유효한 같은 운동 시각의 제곱오차 차이다. 모든 거래에 대한 누락률 검사는 별도다.
- paired.csv는 시드 20쌍 차이의 중앙값이다. controls.csv는 이동 대조군 − 실제 규칙의 1초 헤딩 RMSE 차이다. offsets.csv의 pool은 시점 수, shift는 배열 내 이동량이다. inside_both는 회전이라고 판정된 유효 s만 모아 그 안에서 이동한다. 이동 순서는 분석용이며 실시간 정책으로 적용할 수 없다. 시간 단위로 연속 길이를 보장하지 않는다.
- qa.json의 기준·동기·운동 공백, 잘못된 거리, 빈 자이로 창과 grid_gt_excluded를 먼저 본다. 1초 격자는 시작 후 정수 초에 이미 존재하는 가장 최근 운동 상태를 사용한다. GT 공백이 최장 실패 구간을 둘로 나눌 수 있다. 미사용 합성 검정 자료에서 검토 표시가 있으면 report.py가 중단한다.

## 3. 기존 Stage 4A를 성분별로 다시 실행한다

[Stage 4A 보고서](https://github.com/myoungsunk/sionna-resimulation/blob/64173c5963e5b76c51caf5c97ce2c1b4d1303408/research/palo_validation_20261222/stage4/gen/REPORT_KO.md)의 작업 구조를 사용한다. GEN은 해당 stage4/gen의 절대 경로다. 단독 스크립트 복사로는 경로 의존성을 만족할 수 없다.

1. 원래 실행 머신에서 cache/sets/{Loop,B,Zigzag}_00.csv.gz부터 _19.csv.gz까지 확인한다. 캐시가 없다면 별도 작업 사본에서 기존 환경으로 scripts/f0.py, scripts/meas.py, scripts/select_terms.py, scripts/holdout.py obs, scripts/holdout.py filter 순으로 재생성한다. 기존 산출물을 덮어쓰지 않는다.
2. 원래 분할은 Loop 제외 시 B·Zigzag로 P3/R5, B 제외 시 Loop·Zigzag로 P3/R2, Zigzag 제외 시 Loop·B로 P4/R2다. out/picked_levels.json과 G1–G6 표를 원본과 대조한다. 생성기의 버전과 입력을 고정한 채 최초로 한 벌만 점검한다.
3. 생성한 CSV의 실제 측정 시점과 합성 슬롯을 대응시킨다. bridge는 전체 txn 순서·누락 슬롯 보간·최대 시각 차 0.1 ms·좌표·yaw·포트 전력차를 검사한다. 원래 캐시의 9자리 유효숫자 시각은 보존한다. t와 win의 경계 차이, GT 공백, rt_filled 수를 보고한다. G5 재현은 원래 holdout.py의 집계 방식으로 따로 수행한다.

```sh
python3 -B bridge.py "$SRC/c6_snapshot/inputs/Zigzag.npz" "$GEN/cache/sets/Zigzag_00.csv.gz" old/Zigzag_00 --archive
for mix in syn real_s real_range real_all
do
  python3 -B policy_replay.py "old/Zigzag_00/$mix.npz" --source "$SRC" --out "old_scores/Zigzag_00/$mix"
done
```

syn은 전부 합성, real_s는 편파만 실측, real_range는 거리만 실측, real_all은 둘 다 실측이다. 3개 경로 × 20벌 × 4조합을 완료한 뒤 경로 안에서 정책 이득을 비교한다. real_all은 반복본의 중복을 점검하고 독립 표본으로 세지 않는다. 하이브리드 조합은 같은 거래 내 공동 오차 구조가 깨질 수 있으므로 성분 진단에만 쓴다.

## 4. 새 경로와 전파 관측을 만든다

```sh
python3 -B make_routes.py --out trial --block 0 --family P0F P45F --toy "$SRC"
python3 -B policy_replay.py trial/dev00_P45F/toy.npz --source "$SRC" --out trial_score
python3 -B make_routes.py --out dev_r00 --split dev --rep 0
```

- input.npz의 U는 [초, 그 시점까지의 바퀴 이동 증분 m, 자이로 rad/s], Tr은 [초, x, y, 펼친 yaw rad], X는 [초, s, 거리 m]다. X의 관측란은 비어 있다. win은 시작·끝 초, txn은 1부터 시작한다. toy.npz만 간이 관측이 포함된다. test에는 --toy가 적용되지 않는다.
- poses.csv는 RT용 지도 좌표다. C6 기준에 (2.0476936631970295, 0.00571432716697462) m를 더했다. 태그 높이 0.232 m, 앵커 (5.3586, 0.0156, 1.8) m다. yaw_deg는 전역 방향이다. RT에 넣기 전 장면 경계와 충돌, 위상 중심, 축, LOS 거리 및 경로별 trace_file 대응을 점검한다. poses.csv만으로 전파장이 생성되지는 않는다.
- ideal_D 및 T 열은 참 기하와 순간 각속도로 본 경로 설계 점검용이다. 실제 필터는 자기 추정치와 자이로 이력으로 결정한다. 설계 열을 분류 입력에 절대 넘기지 않는다.
- 운동 오차는 독립적인 가정을 사용했다. 각속도 초기 편향 표준편차 0.03°/s, 편향 랜덤워크 0.0003°/s/√s, 백색 각도 랜덤워크 0.08°/√s, 자이로·바퀴 스케일 표준편차 각각 0.3%, 바퀴 증분 오차 1%다. 실제 측정으로 식별한 값은 아니다. 개발에서 기록과 대조하고 바꾸면 버전을 올린다.

새 RT의 trace는 기존 서버로 따로 만든다. 다음은 기본 R1 한 벌의 예다. 기존 실행 환경에서 GEN, TRACE, INPUT_DIR, RT_OUT을 각각 절대 경로로 정한다. TRACE에는 자세 표의 파일들이, INPUT_DIR에는 dev00_P45F의 poses.csv와 input.npz가 있어야 한다. 신규 경로는 훈련 자료와 겹치지 않는다. 예시의 P4/R2 조합은 Zigzag를 남긴 기존 분할과 맞췄다. 주 조건과 버전을 확정한 뒤 모든 경로에 동일하게 적용한다.

```sh
mkdir -p "$RT_OUT"
python3 -B "$GEN/scripts/gen.py" --route dev00_P45F --gamma 0 --seed 0 --train Loop B --plevel 4 --rlevel 2 --poses "$INPUT_DIR/poses.csv" --trace "$TRACE" --inputs "$INPUT_DIR/input.npz" --out "$RT_OUT/dev00_P45F_r00.npz"
python3 -B bridge.py "$INPUT_DIR/input.npz" "$RT_OUT/dev00_P45F_r00.csv" new/dev00_P45F/r00
python3 -B policy_replay.py new/dev00_P45F/r00/syn.npz --source "$SRC" --out scores/dev00_P45F/r00 --shifts 20
```

기존 gen.py는 경로 이름과 각도로 전력 캐시를 구분한다. 장면·좌표·패턴이 바뀌면 고유한 실행명과 별도 캐시를 쓴다. 새 입력은 원본과 다른 이름으로 새 프로세스에서 처리한다. bridge에서 txn, 시각, 자세가 일치하는지 확인한다. 실측 A·B에 맞춘 pA_dbm, pB_dbm를 쓴다. 이미 변환된 포트를 다시 뒤집지 않는다. 새 경로에서는 rt_filled가 한 건이라도 있으면 다시 trace를 생성한다.

## 5. 검정 동결과 집계

- plans/lock.json은 제안 초안이다. before_test에서 생성기·단일 주 조건·학습 범위·시각 처리·제외 규칙·코드를 고정한다. 개발 자료에서 선택한 뒤 test 결과를 열면 다시 조정하지 않는다. 현장 주행은 이 표에 합산하지 않는다.
- R1의 기존 생성기는 현재 G 기준에 실패했다. R1 결과를 보고 가설을 만들 수 있지만 실측 전이 결론에는 09쪽 재검증을 적용한다. R2는 남긴 주행을 학습에서 빼고 고정 잔차와 시계열 잡음을 따로 맞춘다. R3의 시차는 실제 포트 시각 분포를 우선한다. 기록이 없으면 가정한 시차로 명시한다.
- 검정은 make_routes.py --out test_r00 --split test --rep 0부터 시작한다. 한 조건에서 24블록 × 8종 × 20벌로 구성한다. --rep 0..19와 생성기의 seed를 벌별로 함께 바꾼다. 같은 경로의 poses와 참값은 동일하므로 trace는 한 번만 생성한다. 입력별로 모든 정책이 같은 관측 파일을 읽는다.
- 생성기 내부 난수는 경로 문자열의 문자 코드 합을 사용한다. 서로 다른 경로에 우연히 같은 합이 생길 수 있다. 경로별 seed를 100000 + 1000×블록번호 + 100×경로종번호 + 벌번호로 고정한다. 경로종번호는 make_routes.py의 FAMS에서 0부터 센다. 위 개발 예시의 seed 0은 기능 확인용이다. P0와 P45 간 동일한 잡음으로 확인하려면 생성기 난수 키를 두 경로에 공통으로 준 별도 대조를 실행하고 원본과 구분한다.
- scores/test00_P0F/r00처럼 결과를 둔다. P0F·P45F·S의 첫 벌에는 --shifts 20을 주고 나머지는 생략한다. 같은 RT 조건의 결과만 한 폴더에 모은다. 운영 시간과 저장량은 개발 1블록에서 측정 후 추산한다. 192개가 독립 장소 192곳을 의미하지 않는다.

```sh
python3 -B report.py primary.csv --sim scores --split test --reps 20
python3 -B control_report.py scores matched.csv --split test
```

report.py는 경로종별 및 그룹별 짝 비교와 층별 부트스트랩을 계산한다. control_report.py는 회전 구간 내 이동 대조의 첫 벌만 집계한다. 20회 이동은 시간 조건의 비교 대상이며 독립 주행 수에서 제외한다. 회전 안에서 같은 시점만 선택할 수 있어 이동이 불가능하거나 수용 수가 다르면 별도로 점검한다. 구간은 해당 장면·생성기와 블록 설계에 한정된다. 주 기준선과의 비교를 먼저 수행하고 추가 비교는 계획서 순서를 따른다. 여러 보조 결과에서 가장 좋은 값 하나만 골라 보고하지 않는다.

## 6. 검증 담당자가 제출할 내용

1. 원본과 설정 해시, 학습 주행 목록, 보정·좌표 변환, 전파장과 포트 대응 검측, 누락 거래 수.
2. 세 실측의 재현성, 기존 4조합의 G 검사와 정책 이득, 주요 반례의 분기 재생 결과.
3. 주행별 fixed·turn·both 및 대조군의 헤딩, 위치, 실패율, 최장 실패 시간, 제외율, NIS, 수용 수.
4. 8종 전체 표, 시간·거리·회전 방향별 반례, 점검이 필요한 경로와 이유, 이전 실측까지 포함한 채택·보류 판단.
