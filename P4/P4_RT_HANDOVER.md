# P4 인계 (RT 레인, 2026-12-21, 감사 뒤 보완판)
- 결과 `P4/RESULTS_KO.md`, 실행 기록 `P4/run_info.json`, 감사 `audit/P4_AUDIT.md`. 새 RT 없음.
- **기존 RT 결함:** 왼쪽 벽 1회 반사가 `left_00`과 `left_06` 두 패널에서만, 거의 항상 두 번 더해져 있다. 원인 미확인(앞 판의 "대각선 근처" 설명은 틀렸다). RMS(Δs) 영향: 899 0.0320→0.0315, 궤적 9482 0.0442→0.0326, A1_R19B 0.110→0.062.
- 중복을 뺀 s: 중앙선 `runs/station_poses.csv`의 `s_nodup`, 궤적 `runs/traj_poses.csv.gz`의 `s_nodup`(앵커 5.3586, 0.0156). trace가 없는 MEASTRAJ B·C2와 계획 경로의 L5는 결함을 포함할 수 있고 확인할 수 없다.
- 짧은 주행 6개의 s_L4·s_L5(보관값): `runs/pose_distortion.csv.gz`.
- 바닥 우세는 전체 RMS 기준이다. 궤적 위치의 55%, 특히 1 m 이내에서는 벽 단독 왜곡이 더 크다(`runs/floor_vs_wall.csv`).
- 앵커가 16 mm 다른 두 RT 실행 사이에서 pose별 Δs가 RMS 0.014~0.016 다르다. 통계만 합칠 것.
