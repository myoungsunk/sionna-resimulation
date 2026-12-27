# FREE_ROUTE_R49J_20261225 감사 (2026-12-25)

판정: **ACCEPT** (R49j 설치 뒤 사용. 주행마다 사용자 승인 별도)

대상: `FREE_ROUTE_R49J_20261225` SHA256SUMS 3e618252… (164개, 불일치 0)

직접 다시 돌린 것 (`a.sh`, `a.log`)
- 예전 폴더 4개 체크섬 그대로, 불일치 0.
- 차이 읽기: free_route.sh / free_route_rf.sh는 R49I판에서 폴더 찾기(R49J_* 하나)와 해시 2개만 다름. rf_route.py 동일. draw_route.py / free_route.py는 이어 가기 표시(기본 꺼짐) 전달만 추가.
- 도구의 kit 코드: 내가 따로 준비한 R49j(Pi 준비 경로)와 공통 파일이 모두 같음(MANIFEST만 다름, 도구는 부분 집합).
- 템플릿 MANIFEST 해시: 내 준비본으로 계산해도 397128dd…, 같은 계산이 R49i의 Pi 실제 값 6017da9e…와 일치(대조).
- dryrun 9가지, dryrun_rf 16가지: 수정 세션 결과와 같음(시각만 다름).
- line_limit: 같은 표.
- test_draw_route.py: PASS (Windows, 복사본).
- 주소·계정 이름 검색 0건, __pycache__ 없음.

남은 것
- 설치 폴더가 없거나 둘이면 멈춤(확인). 실제 Pi의 MANIFEST 해시는 설치 뒤에야 확인됨.
- RF 켠 채 이어 가기 실제 발생, Pi 시간: 미시험.
- 돌아오는 plan에서 이어 가기를 켜는 것을 도구가 막지 않음(README 권고만).
- 사용자 결정 필요: 이어 가기 켠 plan의 조각 길이 1.0 → 0.7 m (미반영).
