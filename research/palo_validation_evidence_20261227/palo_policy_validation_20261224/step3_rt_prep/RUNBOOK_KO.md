# 실행 절차: dev00_P0F, dev00_P45F의 새 RT부터 채점까지

RT는 아직 돌리지 않았다. 아래 (b)는 오케스트레이터가 승인한 뒤에 실행한다. 모든 명령은 로컬 Git Bash 기준이다.

```bash
B=/d/SLAM_bot/research/palo_policy_validation_20261224/step3_rt_prep
R=/home/KMS/palo_policy_validation_20261224/step3
PY=/d/SLAM_bot/PALO_validation/stage0/venv/Scripts/python.exe
export PYTHONUTF8=1
```

## 0. 공식 키트가 오면

방법은 둘 중 하나다.

- `scripts/make_plans.py`의 `PROVISIONAL` 상수를 `plans` 명세 값으로 바꾸고 다시 실행한다.
- 키트가 만든 자세 표와 필터 입력을 `plans/<경로>_poses.csv`, `plans/<경로>_inputs.npz`로 넣는다. 자세 표만 바꾸면 `post.py`가 Tr 불일치로 멈춘다. 두 파일을 함께 바꿔야 한다.

```bash
$PY -B $B/scripts/make_plans.py     # 키트 파일을 직접 넣었다면 건너뛴다
$PY -B $B/scripts/pack.py           # server/ 업로드 묶음을 다시 만든다
```

자세가 바뀐 뒤 같은 서버 폴더를 다시 쓰면 추적 코드가 기존 영수증과 다르다며 멈춘다. 새 폴더 이름(`step3_v2` 등)을 `R`로 쓴다.

## (a) 업로드

현재 잠정판은 이미 올려 두었고 해시도 맞다. 다시 만들었을 때만 실행한다.

```bash
ssh -o BatchMode=yes Snowball "mkdir -p $R"
cd $B/server && scp -q ALL_POSES.csv placement_log.csv trace_multi.py run_multi.sh CONTROL_SHA256SUMS PRE_RT_SHA256SUMS Snowball:$R/
ssh -o BatchMode=yes Snowball "cd $R && sha256sum -c PRE_RT_SHA256SUMS"
```

## (b) RT 실행 (승인 후)

```bash
ssh -o BatchMode=yes Snowball "uptime; top -bn1 | sed -n 3p"
ssh -o BatchMode=yes Snowball "cd $R && nohup bash run_multi.sh all 3 > all.log 2>&1 < /dev/null &"
ssh -o BatchMode=yes Snowball "cat $R/all.log"      # all_exit=0 이면 완료
```

- 위치는 3개다. 0번은 두 경로가 함께 쓰는 새 위치, 1·2번은 이미 추적한 Loop 위치(대조)다. 작업자 3개로 약 1분 걸린다.
- 앵커 C0 (5.3586, 0.0156, 1.8) m, 태그 높이 0.232 m, 장면 `scene_f6`, `M7_RT_CONFIG.json`, 이미지 `sha256:18a2a931…`은 Stage 5 실행기와 같다. `trace_multi.py`는 Stage 5 파일 그대로다. `run_multi.sh`는 완료 검사 대상을 C0로 줄이고 부하 확인을 넣은 것만 다르다.
- 유휴 코어가 작업자 수 + 4보다 적으면 종료코드 75로 멈춘다.
- **로컬 대체는 지금 쓸 수 없다.** WSL Ubuntu-24.04의 `~/.local/share/sm0_native_20261104/site-packages`에 sionna-rt 2.0.1, mitsuba 3.8.0, drjit 1.3.1이 있지만 numpy가 1.26.4(서버 2.4.6), Python이 3.12.3(서버 3.11.15)이다. 장면과 추적 코드도 서버에만 있다. 서버가 붐비면 멈추고 보고한다. 필요한 코어가 3개뿐이라 그럴 가능성은 낮다.

## (c) 회수와 확인

```bash
ssh -o BatchMode=yes Snowball "cd $R/C0 && sha256sum -c ../CONTROL_SHA256SUMS && sha256sum -c SERVER_SHA256SUMS"
mkdir -p $B/rt && ssh -o BatchMode=yes Snowball "cd $R && tar cf - C0 all.log logs" | tar xf - -C $B/rt
cd $B/rt/C0 && sha256sum -c SERVER_SHA256SUMS && sha256sum -c $B/server/CONTROL_SHA256SUMS
cd $B && $PY - <<'EOF'
import json
a = json.load(open('rt/C0/RUN_MANIFEST.json')); b = json.load(open('../../../PALO_validation/stage5/rt/out/C0_RUN_MANIFEST.json'))
assert a['status'] == 'COMPLETE' and a['failure_log'] == [] and a['locations'] == 3
assert all(a[k] == b[k] for k in ('anchor_xyz_m', 'tag_z_m', 'image', 'versions', 'solver_config'))
x, y = a['input_code_sha256'], b['input_code_sha256']; own = {'/work/run_multi.sh', '/work/ALL_POSES.csv', '/work/placement_log.csv'}
assert x.keys() == y.keys() and {k for k in x if x[k] != y[k]} <= own; print('장면, 설정, 코드 동일 PASS')
EOF
```

대조 위치 두 개의 npz가 기존 Loop trace와 바이트까지 같아야 한다. 다르면 여기서 멈춘다.

## (d)–(f) 0° 포트 전력, R0·R1 관측, 정책 재생

```bash
$PY -B $B/scripts/post.py dev00_P0F dev00_P45F --trace $B/rt/C0/trace --train Loop B --plevel 4 --rlevel 2
```

약 1분 걸린다. 한 명령이 아래를 차례로 한다.

- (d) `gen.power()`가 `rtpost.synth()`로 0° 첫 경로 전력을 계산한다(중복 경로 전부 제거, 실측 A = LP −45°).
- (e) R0: 검출된 쌍의 RT s를 그대로 쓰고, 거리는 C6 모델 + 0.06 m 백색 잡음이다. R1: `gen.generate()`를 Stage 4A 잔차·누락·거리 모델로 20벌(벌 번호 0–19). 운동 입력 U는 모든 조건과 벌에서 같다.
- (f) step1 `policy.py`로 fixed, diag, turn, both, turn_other × 초기값 10–29를 재생하고 1초 격자로 채점한다.

`--train`, `--plevel`, `--rlevel`은 아직 정해지지 않은 항목이다(REPORT_KO.md의 DECISION_NEEDED 2). 다른 분할은 `Loop Zigzag 3 2`(B 분할), `B Zigzag 3 5`(Loop 분할)이며 `--out`을 따로 준다.

실행 전 연결 시험(RT 없음, 기존 Loop trace 사용): `cd $B/scripts && $PY -B test_post.py`

## (g) 남길 기록

| 항목 | 파일 |
|---|---|
| 자세 | `plans/*_poses.csv`, `server/ALL_POSES.csv` |
| trace | `rt/C0/trace/*.npz`, `rt/C0/RUN_MANIFEST.json`, `rt/C0/SERVER_SHA256SUMS` |
| 포트 전력 | `out/run/<경로>_port_power.csv` |
| 관측과 누락 코드 | `out/run/<경로>_{R0,R1}_{00..19}.csv.gz`의 `missing_code`, `range_code`. 벌별 집계는 `out/run/qa.json` |
| 채점 | `out/run/by_seed.csv`, `out/run/paired_by_set.csv` |
| 입력 해시 | `out/run/qa.json`(자세, 입력, trace, FFD, 코드), `server/PRE_RT_SHA256SUMS` |
| 서버 부하와 종료코드 | `rt/all.log` |
