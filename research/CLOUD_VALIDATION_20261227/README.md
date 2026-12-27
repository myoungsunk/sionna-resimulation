# 클라우드 검증 자료 (2026-12-27 업로드)

| 폴더 | 내용 | 상태 |
|---|---|---|
| `sparse_calibration_20261224/` | 보정 station 수를 22→7→3→1로 줄인 heading RMSE 비교, 관측 모델 비교, 나머지 6개 주행 확인. 코드·입력·결과·그림 | 완료. 먼저 읽을 것은 폴더 안 `README.md` |
| `sparse_calib_quickcheck_20261224/` | 정지 데이터로 한 사전 점검 스크립트 | 스크립트만 있음. 입력 `/tmp/pts.csv`는 이 폴더에 없음 |
| `palo_0deg_drive_draft_20261224/` | 0° 고정 실험의 주행 궤적 초안(4판)과 Loop 판정 기준 기록 | 초안. 주행 결과가 아님 |

파일 확인: 이 폴더에서 `sha256sum -c SHA256SUMS`. 모든 파일은 Git LFS 없이 일반 git으로 올렸다.
