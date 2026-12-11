# 정지 스캔 기준 지도(REFERENCE_MAP_STATIC_20261203) 위에 B·C2의 라이다 맞춤 경로와 odom 경로를 겹친다. 읽기 전용.
# P01 좌표 → 지도 좌표: x_map = x + REAR0, y_map = y + LATERAL0 (계획 파일 end_wall의 rear0_m, lateral0_m). 회전은 넣지 않았다.
import sys, json, os, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family'] = 'Malgun Gothic'; plt.rcParams['axes.unicode_minus'] = False
PRE = chr(92)*2 + '?' + chr(92); LP = lambda p: PRE + os.path.abspath(p)
MAP, R = sys.argv[1], sys.argv[2]; REAR0, LAT0 = 2.0476936631970295, 0.00571432716697462
m = np.load(MAP+'/reference_map_points.npz')['xy_m']; ref = np.load(LP(R+'/full/run_b_loop3/F6_execute_E1/collection/capture/alignment_reference.npz'))['cloud']
fig, axs = plt.subplots(2, 1, figsize=(17, 9))
for ax, (name, col) in zip(axs, [('B', R+'/full/run_b_loop3/F6_execute_E1/collection/capture'), ('C2', R+'/c2/run_c2_zigzag3/F6_execute_E1/collection/capture')]):
    rows = [r for r in map(json.loads, open(LP(col+'/lidar_estimate.jsonl'))) if r.get('kind') == 'scan' and r.get('fit') and not r.get('error')]
    f = np.array([r['fit'] for r in rows]); o = np.array([r['odom_seed'] for r in rows])
    ax.plot(m[:, 0], m[:, 1], '.', ms=1, color='#555', label='기준 지도(정지 스캔 51장, 2 cm)')
    ax.plot(ref[:, 0]+REAR0, ref[:, 1]+LAT0, '.', ms=4, color='#1f77b4', label='P01 기준 점구름(옮긴 것, 겹치면 변환이 맞음)')
    ax.plot(o[:, 0]+REAR0, o[:, 1]+LAT0, color='#2ca02c', lw=1.2, label='odom만으로 본 경로(odom_seed)')
    ax.plot(f[:, 0]+REAR0, f[:, 1]+LAT0, color='#d62728', lw=0.9, label='라이다 맞춤(fit, 날 값)')
    ax.plot(REAR0, LAT0, 'g^', ms=10)
    ax.set_aspect('equal'); ax.set_xlim(-0.3, 12.6); ax.set_ylim(-1.6, 1.6); ax.legend(loc='lower right', ncol=4, fontsize=8)
    ax.set_title('%s (R13): 기준 지도 좌표(x = 뒤 끝 벽에서, y = 복도 가운데에서)' % name); ax.set_ylabel('y [m]')
axs[-1].set_xlabel('x [m]'); fig.tight_layout(); fig.savefig('map_overlay_B_C2.png', dpi=120)
d = np.abs(ref[:, 1][(ref[:, 1] > .7) & (np.abs(ref[:, 0]) < 3)]+LAT0).mean(), np.median(m[(m[:, 1] > .7) & (m[:, 1] < 1.2) & (m[:, 0] > 0) & (m[:, 0] < 5), 1])
print('왼쪽 벽 y: P01 점구름(옮김) %.3f, 기준 지도 %.3f' % d)
