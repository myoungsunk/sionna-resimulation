# PRERUN: 개발 48경로 (RT 실행과 결과를 보기 전에 고정) 2026-12-25 01:42:06 +0900

- **개발 자료다.** 10쪽 채택 검사를 판정으로 쓰지 않는다. `--split test`는 경로, 관측, 점수 모두 만들지 않는다. 예외는 키트 check_kit.py가 배포된 plans/test.csv를 메모리에서 대조하는 부분뿐이다(파일 출력 없음).
- 키트: PALO-policy-kit.zip sha256 778a620b…d8e2. 사본 `kit/`을 수정 없이 쓴다(Windows용 수정 0건). C6 원본은 prepare.py로 해시를 확인해 넣었다.
- 경로: `make_routes.py --split dev --rep 0..19`. 6블록 × 8종. 자세는 벌과 무관하게 같고 운동 오차만 벌마다 다르다. 같은 블록의 8종은 운동 난수 시드를 공유한다(키트 그대로).
- RT: step3에서 확인한 Snowball 장면 scene_f6, C0 (5.3586, 0.0156, 1.8), 태그 0.232 m, M7_RT_CONFIG.json, 이미지 sha256:18a2a931…, trace_multi.py 그대로. run_multi.sh는 nice 15→19, 작업자 상한 96→64만 바꿨다. 장착각 0°.
- 위치: 24,285슬롯을 (x, y, z) 완전 일치로 묶어 6,578위치 + Loop 대조 2위치. 대조 npz가 기존과 바이트까지 같지 않으면 후처리 전에 멈춘다.
- R1(주): `gen.py --gamma 0 --train Loop B --plevel 4 --rlevel 2`(나머지 기본값: sens 0, cap train, misscal 없음). seed = 100000 + 1000×블록 + 100×경로종 번호(A,D,P0F,P45F,P0S,P45S,S,Z = 0..7) + 벌. --rep과 함께 바꾼다. gen.py는 PALO_validation의 작업 사본(`work/tree`)에서 실행한다.
- 자세 표의 trace_file만 중복 제거한 번호로 바꿔 gen.py에 준다. bridge.py에는 키트 input.npz를 그대로 준다.
- R0(보조): step3 post.py의 r0() 그대로. 검출된 쌍의 RT s + C6 거리 모델 + 0.06 m 백색 잡음. 운동 오차는 R1과 같은 벌별 실현. 거리 잡음 시드는 R1과 같은 경로별 시드 식을 쓴다. s는 벌 사이에 같다.
- bridge에서 rt_filled가 1건이라도 있으면 해당 위치를 다시 추적하고, 남으면 멈춘다.
- 재생: policy_replay.py의 7방법, 초기값 10–29. `--shifts 20`은 P0F, P45F, S의 r00만.
- 집계: report.py --split dev --reps 20, control_report.py --split dev. dev에서 report.py는 부트스트랩 구간을 내지 않는다(빈칸). 보고하지 않는 구간을 따로 만들지 않는다.
- 보조 집계(summarize.py): 초기값 20개 짝 차이의 중앙값 → 20벌 평균 → 경로종 동일 가중 → 블록 평균. 블록 SD는 ddof=1, 벌 폭은 벌마다 6블록 평균을 낸 뒤 20벌의 SD·최소·최대. 정책별 RMSE도 초기값 중앙값에서 시작해 같은 순서다. turn_other, H0, H1은 report.py에 없어 같은 순서로 따로 낸다.
- D·T 칸은 fixed_cells.csv(fixed 필터 추정 헤딩)의 값이다.
- P0/P45 공통 잡음 대조(README 5절)는 실행하지 않는다. gen.py의 난수 키를 고쳐야 하기 때문이다.
- 정책, 임계값(37.5°, 2°/s, 0.5초), NIS, 시드, 채점, 경로, 판정선은 결과를 보고 바꾸지 않는다. 임계값 변형을 돌리지 않는다.

코드와 입력 해시:

    850ca80b606ae19033d055c50511b0b66c92b488b2d7e76eac89ce46a1b2cd66 *scripts/prep.py
    97044012a49f684fb47960dad3a1d3ebef27e1a20a95ad142d49fe8a292ab6c6 *scripts/tree.py
    ac3559a41eb8dde8f08fc22772231fb74c0930ec202a181e6c6a6cc1409faabf *scripts/pipeline.py
    b278fcce6059d77901a8cf214110dd213de5ea080b11840423222349d15b07fd *scripts/test_pipeline.py
    57169f6154995fb9f147881d3a8ba5259387cdee553e91a1b9c6d74d0b4e9e69 *scripts/crosscheck.py
    0f9d1f134ea54f47a9f4db34809b65848df9d7a501ce78673af7b965683f023d *../step3_rt_prep/scripts/post.py
    729b74bd437fdf60bd819dc9622860c4db926313b5277a409478d8fb2fbfdf15 *kit/bridge.py
    03d1b4f4d023292ebbae5273369e532948d89e26413d1078d0b6c5c5f7d8247e *kit/check_kit.py
    f8573a429f1b18e6549a4aec5a6c69c6a8b7768c9230a14457e26007e04e7900 *kit/control_report.py
    e8c20738315db00db9c8d754f5ac0022263d5d8748edc360ba5e52e2ce0c5071 *kit/make_routes.py
    eff9f8d4264328021bf762461e254e5b26a197b993c60da8e3c97dad6dd40867 *kit/policy_replay.py
    feee11290ddbfbb6e52771ac1b9c78a1a9b9b245aa25e549e2d054214ad08aff *kit/prepare.py
    4876d2078cb18e0c68d6a784af307f8a20fc649e59705abad447774ca16e5b2c *kit/report.py
    bd7b036954c51b84ddd657fc4889ed3cbcdaca3a7295d93952dc422bd91ee591 *kit/plans/dev.csv
    fe9890ff0a0bb558df1a0dcb2b2a6b6d81d6b01791092828d0ce6100290c1f66 *server/ALL_POSES.csv
    572a6170a18a7ecaccf8d5d9c79ead8bfc66a052adb0f964c3e08de2b370028e *server/CONTROL_SHA256SUMS
    5389f76797bfb0467b78f854fce697ee8431a3ff8417abe3e49dd50044d30c91 *server/PRE_RT_SHA256SUMS
    437b139b48bd5cff2b5946cc53466cc0377f690da9d1a1c0b80ee244ed3c2fae *server/placement_log.csv
    39db91158ca0d6033cbec20acd5e56b1b725f1a37293134e376cb331785bac34 *server/run_multi.sh
    35b56cbe21cd626cdaf60e2c9f5674f00a6da9d90177bc0aba3c8f4506437483 *server/trace_multi.py
    8f1e338e7e67c3e3fc96d1b6ea7becaed22384f4e869cdd54a26136edbff12ce *work/tree/PALO_validation/stage4/gen/scripts/gen.py
    f6d05b2a150d35a060f6732799dd30a8ae39a96ab0cc2cf3dd7394213dc0e7d4 *out/gen_tree_sha256.json
    aef1fdf5341dca5bb217c6a273adb41db495b3a6fb9013d897dc11a8b54888ae *out/pre_rt_routes.csv
    7224f26761843266a9bdc3841b526815b66171530447b52f33ef740a8636b6a7 *routes/dev_r00..r19 input.npz 960개 이어붙임
