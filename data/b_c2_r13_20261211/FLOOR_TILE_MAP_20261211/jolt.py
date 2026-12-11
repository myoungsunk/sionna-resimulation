# 직선 구간에서 방향 속도(odom yaw = IMU)의 순간 튐을 찾고, 그때 바퀴·캐스터가 타일 어느 자리에 있었는지 본다. 읽기 전용.
import sys, json, bisect, math, os
import numpy as np
LP = lambda p: chr(92)*2 + '?' + chr(92) + os.path.abspath(p)
TILE, Y0 = 0.60, -0.23
def run(name, cap):
    est = [r for r in map(json.loads, open(LP(cap+'/lidar_estimate.jsonl'))) if r.get('kind') == 'scan' and r.get('fit') and not r.get('error')]
    ts = np.array([e['scan_t'] for e in est]); fx = np.array([e['fit'] for e in est]); win = [e['window'] for e in est]
    od = [json.loads(l) for l in open(LP(cap+'/rf_odom.jsonl'))]
    t = np.array([o['source_mono'] for o in od]); p = np.array([o['raw_odom'] for o in od])
    k = np.r_[True, np.diff(t) > 1e-3]; t, p = t[k], p[k]
    dt = np.diff(t); w = np.unwrap(p[:, 2]); wr = np.diff(w)/dt; v = np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1]))/dt; tm = (t[1:]+t[:-1])/2
    n = 19; pad = np.pad(wr, n//2, mode='edge'); med = np.array([np.median(pad[i:i+n]) for i in range(len(wr))])
    res = np.abs(wr-med)                       # 1초 중앙값에서 벗어난 방향 속도 [rad/s]
    i = np.clip(np.searchsorted(ts, tm), 1, len(ts)-1); gap = np.minimum(np.abs(tm-ts[i-1]), np.abs(tm-ts[i]))
    W = np.array([win[j] for j in i]); x, y, h = fx[i, 0], fx[i, 1], fx[i, 2]
    line = np.array([s.startswith('L') for s in W]) & (v > 0.03) & (gap < 0.5) & (dt < 0.2)
    print(name, 'odom Hz', round(1/np.median(dt), 1), 'straight samples', int(line.sum()), 'res deg/s p50 p90 p99 max', [round(float(math.degrees(q)), 2) for q in (np.percentile(res[line], 50), np.percentile(res[line], 90), np.percentile(res[line], 99), res[line].max())])
    thr = np.percentile(res[line], 95); J = line & (res > thr)
    def tab(label, px, py):
        ph = np.mod(px-0.0, TILE); b = (ph/0.06).astype(int)
        r = [J[line & (b == q)].mean() if (line & (b == q)).sum() > 30 else float('nan') for q in range(10)]
        dy = np.abs(np.mod(py-Y0+TILE/2, TILE)-TILE/2)
        near, far = line & (dy < 0.03), line & (dy > 0.10)
        print('  %-12s x위상(6cm칸) 튐비율%%:' % label, ' '.join('%4.1f' % (100*q) for q in r), '| 세로틈 3cm안 %.1f%% (n=%d) vs 10cm밖 %.1f%% (n=%d)' % (100*J[near].mean() if near.sum() else float('nan'), near.sum(), 100*J[far].mean(), far.sum()))
    c, s = np.cos(h), np.sin(h)
    for label, ox, oy in [('왼바퀴', 0, .144), ('오른바퀴', 0, -.144), ('왼캐스터', -.177, .064), ('오른캐스터', -.177, -.064)]:
        tab(label, x+ox*c-oy*s, y+ox*s+oy*c)
    # 구간별 튐 비율
    ws = []; [ws.append(q) for q in W[line] if q not in ws]
    print('  구간별 튐%:', ' '.join('%s:%.0f' % (q, 100*J[line & (W == q)].mean()) for q in ws))
    top = np.argsort(-np.where(line, res, 0))[:8]
    print('  가장 큰 튐:', [(W[j], round(float(x[j]), 2), round(float(y[j]), 2), round(math.degrees(float(res[j])), 1)) for j in top])
run('B', 'RECOVERY_B_R13_20261211/capture'); run('C2', sys.argv[1])
