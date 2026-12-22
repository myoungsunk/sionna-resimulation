# 짧은 주행 6개 원시 H의 서버 보관 목록 (2026-12-21)

결론: **6개 모두 `H_LoS.npy`와 `H_full.npy`가 서버에 남아 있다.** 복사하지 않았다(읽기와 해시 계산만).

- 위치: `/home/KMS/F6_ANCHOR_ROT_RT1_20261213_GDgQlRTt/rt_cache/dynamic_<run>/`
- 형식: complex128, 축 `[alpha, pose, 주파수, RX, TX]` = `(3, pose 수, 257, 2, 2)`. RX·TX 순서는 `LP_plus45`, `LP_minus45`다. NPY 헤더에서 확인했다.
- **앵커 회전 alpha 축은 0/45/90°다. 기존 앵커 자세는 `[0]`뿐이다**(`ALPHAS.json`).
- `H_LoS`는 depth 3 추적에서 직접파만 고른 것, `H_full`은 depth 3 전체다.
- 6개 run 모두 두 H의 sha256이 `RT_CACHE_MANIFEST_DYNAMIC.json`의 기록값과 같다(오늘 다시 계산).
- **앵커 좌표가 정지 RT와 다르다.** 주행 추적은 (5.3586, 0.0156, 1.8), 정지 899와 P3는 (5.3564, 0, 1.8)이다(`trace_anchor_rot_rt1.py`의 `ANCHORS`). L3와 비교할 때는 주행 쪽 앵커를 써야 한다.

| run | pose | 파일 | 크기 (byte) | sha256 |
|---|---:|---|---:|---|
| A1_R19B | 955 | `H_LoS.npy` | 47123648 | `bd96cc1d84290203d63edca6b812c01470388a21e4a5ee011dc7887e6eb0072c` |
| A1_R19B | 955 | `H_full.npy` | 47123648 | `a06ec25d5410e1f951f3d46838367e3786e87b01ec9839f49ac15b2aced8b150` |
| A2_R19B | 534 | `H_LoS.npy` | 26349824 | `767e2ad52b4e9e8f1ab6c71fb790eda441296113b5bccf085dd6c3833eb081c8` |
| A2_R19B | 534 | `H_full.npy` | 26349824 | `491aff3a5178e0a02c909a528889c5a59a8e72376e45710825a70dff4ae57a72` |
| A2_R20 | 958 | `H_LoS.npy` | 47271680 | `7cdb16e1d30118b5ee3d0e392eb05878018ebe848768d2c327f5a66a93f918b5` |
| A2_R20 | 958 | `H_full.npy` | 47271680 | `115a79704b43eea62c388ed5a16c2eb6cca2000603ecfee45fe94af910d38b34` |
| C2S_R20 | 968 | `H_LoS.npy` | 47765120 | `c08600f57358f188b3ca864db04521f7fb52be2db6559a8031b8b1be5e1f8239` |
| C2S_R20 | 968 | `H_full.npy` | 47765120 | `87d9cfc14c20aa2e713bb656e9766d167b7581f0a8fdb3166c0fb3fcd451cd07` |
| S1_R18 | 1517 | `H_LoS.npy` | 74854976 | `26fc157f05f66659845ff3a831c92fb60e9246a38507717894150dfa2586b00e` |
| S1_R18 | 1517 | `H_full.npy` | 74854976 | `37f5c46cec1a96284beab7f0d4a007da3e993f3261c2b4f6ee54d5bc1f79f573` |
| S2_R18 | 445 | `H_LoS.npy` | 21958208 | `7307ad7f5eed8dbd828279f685de761d69ff30d3a5122a5858c2cfc6bf360397` |
| S2_R18 | 445 | `H_full.npy` | 21958208 | `1bb03c6bf3f30b9d87a5c86e83cd6610b69c5e238fee1bfa54b820a076016cfd` |

합계 531 MB(12개 파일). 크기는 `ls`, 해시는 `sha256sum`으로 확인했다.

30% LE를 다시 계산할 때 필요한 짝 파일(같은 폴더):

| run | `POSES.csv` sha256 | `tau_los_s.npy` sha256 |
|---|---|---|
| A1_R19B | `be3a663fd5b66fd6e92ed015bed043b3343673b3ed4b0cd1d4db25055e2bfe15` | `638e29ab5af478623003da0e41b449f3bdbaa2e3d32a88ac50621b123a77d726` |
| A2_R19B | `c77a4e403452f4823b2540e57d27ed5f6063b0cfc09a9960ef55f4cf4792f151` | `e47e43ae0e878b8d65c79a010d084746a9c720f5a27a7c5b7e6843e1df3c0427` |
| A2_R20 | `83e44e9f23e12c563432a4067f7c680cd01b3a56f73577ce01b27348b39ad353` | `dd393aa5b5aa8868b8ccfab594d785b4ae9ad295433a676816eb595840223529` |
| C2S_R20 | `b970de83e26a43938583f5282dfb4cd2ffba0d355223d5dcbd03933b81525dd1` | `af53e77bde7f9c35c71c2490851d2315052c63b80f080f18ed16e9525a970933` |
| S1_R18 | `066c7b136e5a7f7564818f13383bf6ef568d8e9c59286c214753515d831bee8b` | `bd376bb1c61bfce1552046d708dbd7c05f860309ee11a07b1726def00c013b9c` |
| S2_R18 | `eb4b36099775a535d46bfc621efef03a62367a23683eb0795a89561addffcc0f` | `bada3bcad99bd2ef1d7819e5a396436ba9b642487f2fe7297adb6c1ec8f5fb87` |

같은 `rt_cache/`에 `dynamic_B`, `dynamic_C2`, `static_899`, `nadir_36`의 원시 H도 있다. 경로 단위 추적(Jones, 지연, 각도)은 `rt1/trace/position_*.npz`에 있다. 이들은 존재만 확인했다.
