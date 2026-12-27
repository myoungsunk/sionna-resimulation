# DRAW_ROUTE_PIECE07_20261225 감사 (2026-12-25)

판정: **ACCEPT** (R49j 설치 뒤, 이어 가기를 켠 plan을 만들 때 쓰는 도구)

대상 SHA256SUMS 2d775d2e… (159개, 불일치 0). R49j 후보, FREE_ROUTE_R49J_20261225, R49j 작업 폴더 체크섬 그대로.

직접 확인한 것
- 차이: free_route.py 3곳뿐(REAIM_LINE_M = 0.7, parse에 최대 길이 인자, 이어 가기 켠 경우에만 0.7 전달). draw_route.py와 kit은 전 폴더와 같음.
- test_draw_route.py PASS (Windows 복사본): 켠 plan 조각 ≤ 0.7 m, 합친 직선·꺾임은 끈 plan과 같음.
- 가상 주행 3개를 내 준비본(R49j)으로 다시 돌림(b.sh, vpiece.txt): piece_10은 REAIM_LINE_LIMIT로 끝남, piece_07과 trip_07은 완주. 결과 종류는 수정 세션과 같고 끝 오차 숫자는 mm 단위로 다름(0.5 / 3 cm vs 1 / 2 cm). vmax 0.06, wmax ≤ 0.1.
- 주소·계정 이름 검색 0건, __pycache__ 없음.

남은 것
- 실제 로봇 미실행. 조각이 늘어 서는 횟수 증가(4 m: 4 → 6).
- 가상 주행 숫자가 실행마다 조금 다름(결과 종류는 같음).
- 돌아오는 plan에서 이어 가기를 켜는 것은 도구가 막지 않음.
