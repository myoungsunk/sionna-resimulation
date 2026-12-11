# 타일 틈 + 계획 경로 + 실제 경로(라이다 맞춤) 그림. 읽기 전용, 증거 파일을 바꾸지 않음.
import json, math, sys
import numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family'] = 'Malgun Gothic'; plt.rcParams['axes.unicode_minus'] = False
F = '.'; P = '../../pi_fafb13c7_06d_E_20261209/E12_lidar_rf_06i/s2_c707_20261210/r7_runs'
RUNS = [('B (R13) 27/46에서 정지', P+'/plans/b_loop3_p01.json', F+'/RECOVERY_B_R13_20261211/capture/lidar_estimate.jsonl'),
        ('C2 (R13) 17/99에서 정지', P+'/plans/c2_zigzag3_p01.json', P+'/runs_r13/c2/run_c2_zigzag3/F6_execute_E1/collection/capture/lidar_estimate.jsonl')]
# 사용자 현장 관찰(12-11): 타일 60 cm, P01에서 세로 틈이 오른쪽 23 cm·왼쪽 37 cm, 가로 틈은 바퀴 바로 앞.
TILE, Y0 = 0.60, -0.23
X0, X0_ERR = 0.05, 0.03   # 가정: "바퀴 바로 앞"을 바퀴 축 앞 5±3 cm로 둠. 현장 실측 필요.
WALL_L, WALL_R = 0.973, -1.005   # 기준 스캔의 왼쪽 벽 맞춤, 폭 1.978 m
WHEEL_R, CASTER_R = 0.144, 0.188 # TB3 Waffle Pi 표준 모델 값(실측 아님)
def plan_xy(steps):
    x = y = h = 0.0; pts = [(x, y)]; turns = []
    for s in steps:
        if 'line_m' in s: x += s['line_m']*math.cos(h); y += s['line_m']*math.sin(h); pts.append((x, y))
        else: h += math.radians(s['turn_deg']); turns.append((x, y))
    return np.array(pts), turns
fig, axs = plt.subplots(2, 1, figsize=(16, 9.5))
for ax, (title, plan, est) in zip(axs, RUNS):
    steps = json.load(open(plan))['steps']; pts, turns = plan_xy(steps)
    ok, bad, last = [], [], None
    for l in open(est):
        r = json.loads(l)
        if r.get('kind') != 'scan': continue
        if r.get('fit') and not r.get('error'): ok.append(r['fit'][:2]); last = r['fit']
        elif last: bad.append(last[:2])
    ok = np.array(ok)
    ax.axhspan(WALL_R, WALL_L, color='#f4f4f4'); ax.axhline(WALL_L, color='k', lw=2); ax.axhline(WALL_R, color='k', lw=2)
    for k in range(-2, 3):
        y = Y0 + TILE*k
        if WALL_R < y < WALL_L: ax.axhline(y, color='#c77700', lw=1.6)
    for k in range(-4, 12):
        x = X0 + TILE*k
        ax.axvspan(x-X0_ERR, x+X0_ERR, ymin=0, ymax=1, color='#c77700', alpha=0.25); ax.axvline(x, color='#c77700', lw=0.8, ls='--')
    ax.plot(pts[:, 0], pts[:, 1], color='#1f77b4', lw=2.2, label='계획 경로')
    ax.plot(ok[:, 0], ok[:, 1], color='#d62728', lw=1.3, label='실제 경로(라이다 맞춤)')
    if bad: b = np.array(bad); ax.plot(b[:, 0], b[:, 1], 'kx', ms=5, label='맞춤 실패 스캔(직전 위치에 표시)')
    ax.plot(0, 0, 'g^', ms=11, label='P01 출발'); ax.plot(last[0], last[1], 'r*', ms=17, label='정지 위치')
    for (cx, cy), c in [((last[0], last[1]), '#d62728')]:
        t = np.linspace(0, 2*np.pi, 90)
        ax.plot(cx+WHEEL_R*np.cos(t), cy+WHEEL_R*np.sin(t), color=c, lw=0.9, ls=':')
        ax.plot(cx+CASTER_R*np.cos(t), cy+CASTER_R*np.sin(t), color=c, lw=0.9)
    ax.set_aspect('equal'); ax.set_xlim(-2.1, 6.6); ax.set_ylim(-1.12, 1.12)
    ax.set_title(title + '  |  주황 실선: 세로 틈(위치는 사용자 관찰), 주황 점선·띠: 가로 틈(위치 가정 ±3 cm), 빨간 원: 정지 위치에서 제자리 회전 때 바퀴(점선)·뒤 캐스터(실선)가 도는 자리')
    ax.set_xlabel('복도 방향 x [m] (P01 기준, 앞이 +)'); ax.set_ylabel('y [m] (왼쪽이 +)'); ax.legend(loc='upper left', ncol=5, fontsize=8)
fig.tight_layout(); fig.savefig('FLOOR_TILE_MAP_20261211/tile_map_B_C2.png', dpi=130)
