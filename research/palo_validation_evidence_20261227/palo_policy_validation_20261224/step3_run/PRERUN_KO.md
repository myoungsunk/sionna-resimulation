# PRERUN (결과를 보기 전에 고정) 2026-12-25 01:25:47 +0900

- **잠정(PROVISIONAL)**: 공식 dev00가 아니다. 개발 자료이며 미사용 검정 자료로 세지 않는다. PALO-policy-kit.zip은 실행 직전 Downloads에 없었다.
- 경로: step3_rt_prep의 dev00_P0F, dev00_P45F 그대로.
- R1 계수: Loop + B 맞춤, P4/R2 (post.py 기본값).
- R0 거리: C6 모델 + 0.06 m 백색 잡음. R0의 s는 결정적이다.
- 운동 오차: 자이로 편향 0.03°/s, 잡음 0.08°/√s, ds = 0. 모든 벌에서 같은 한 실현이다.
- 관측 벌: post.py가 지원하는 대로 R1 20벌(0–19), R0 20벌(거리 잡음만 다름). 벌 하나를 정책 5종이 공유한다. 초기값 10–29.
- R1 관측 잡음은 두 경로 사이에 짝이 맞지 않는다(난수가 경로 이름에 달림). 수용하고 기록만 한다.
- 채점: step1 policy.py, 1초 격자. 집계: 벌마다 초기값 짝 차이의 중앙값, 이어서 벌 평균, 최소–최대, 양수 개수.
- 10쪽 채택 검사는 적용하지 않는다. 정책, 임계값, 경로, 판정선은 결과를 보고 바꾸지 않는다.
- 대조 위치 1·2의 trace가 CONTROL_SHA256SUMS와 바이트까지 같지 않으면 후처리하지 않고 멈춘다.

코드와 입력 해시:

    0f9d1f134ea54f47a9f4db34809b65848df9d7a501ce78673af7b965683f023d *scripts/post.py
    3b2ea6c4b75b9f37960d1a330e08494d56f181a877f6807e6cae23574989ab27 *../step1/scripts/policy.py
    8f1e338e7e67c3e3fc96d1b6ea7becaed22384f4e869cdd54a26136edbff12ce */d/SLAM_bot/PALO_validation/stage4/gen/scripts/gen.py
    cc6b4e065c045a906497f8e2888d93e7f8dde000f7b9da06fe8396b7395e9c65 *server/ALL_POSES.csv
    42625aed56bcc6a585bdc6a1912575844c8f821a3b8cc4157bd467c8fa5b7dd3 *server/CONTROL_SHA256SUMS
    acf905f286c418a1a75998d651a7750df960b2c049cc354929aa73ec4f5d8104 *server/PRE_RT_SHA256SUMS
    437b139b48bd5cff2b5946cc53466cc0377f690da9d1a1c0b80ee244ed3c2fae *server/placement_log.csv
    2fdc727370a54922945ee80999005225e84126640c6fac45629ff97e8f9d6fe6 *server/run_multi.sh
    35b56cbe21cd626cdaf60e2c9f5674f00a6da9d90177bc0aba3c8f4506437483 *server/trace_multi.py
    b3014dc37500cff14bd6d43a97d579b2ba70266e95e0ecdcebb92d94a3b9be82 *plans/dev00_P0F_inputs.npz
    b3df9edba5e1e75b17d8893b6f3a850fea5e0075532cec9fca38cf24b369e3d5 *plans/dev00_P45F_inputs.npz
    2f4a9c53d6c4541375e5cab43c18a4720334fba460f76462697786fcab2b5f41 *plans/dev00_P0F_poses.csv
    cc2690bfc028cfd3b15540b1874ca795f2282be6d28bd1dabcf2998e91255995 *plans/dev00_P45F_poses.csv
