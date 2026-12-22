"""P6b 감사 반영용 보조 수치. 저장된 CSV만 읽고 화면에만 쓴다. 저장소 루트에서: python -B static_extra.py <결과폴더>"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
R = Path(sys.argv[1]); m = pd.read_csv(R/'static_yaw.csv'); c = pd.read_csv(R/'static_course_check.csv').set_index('campaign'); q = pd.read_csv(R/'mount_segments.csv')
m['campaign'] = m.station.str.split('/').str[1]; s = m.groupby('station').agg(campaign=('campaign', 'first'), h=('h0_deg', lambda v: -v.iloc[0])); assert len(m) == 899 and len(s) == 26
print('0도 자세의 스캔 헤딩(-h0), 26 station: 평균 %.2f SD %.2f 범위 %.1f~%.1f' % (s.h.mean(), s.h.std(), s.h.min(), s.h.max()))
for k in c.index: print(k, '-h0 평균 - station 진행 방향 = %.2f' % (s.h[s.campaign == k].mean()-c.course_deg[k]))
o = m[m.yaw_source != 'ANCHOR']; l = o[o.yaw_source == 'LIDAR']; w = o.off_wall+o.h0_deg
print('회전 뒤 단차(0도 자세 대비): 스캔 맞춤 eps 평균 %.2f 중앙값 %.2f (n %d), 벽 방향 평균 %.2f 중앙값 %.2f (n %d)' % ((l.off_lidar+l.h0_deg).mean(), (l.off_lidar+l.h0_deg).median(), len(l), w.mean(), w.median(), len(o)))
def amp(z): r = np.radians(z.psi_deg); return np.hypot(*np.linalg.lstsq(np.c_[np.ones(len(z)), np.cos(r), np.sin(r)], z.off_lidar-z.off_wall, rcond=None)[0][1:])
t = np.radians(np.arange(0, 360, 10)); assert abs(amp(pd.DataFrame(dict(psi_deg=np.degrees(t), off_lidar=1+.3*np.cos(t-1), off_wall=0*t)))-.3) < 1e-9
a = m.groupby('station')[['psi_deg', 'off_lidar', 'off_wall']].apply(amp); print('스캔 맞춤 - 벽 방향의 1psi 진폭, station별: 중앙값 %.3f 최대 %.3f (%s)' % (a.median(), a.max(), a.idxmax()))
def pool(z): g = np.sign(z.fwd_m); return -np.degrees(np.arctan2((z.lat_m*g).sum(), (z.fwd_m*g).sum()))
rng = np.random.default_rng(20261221)
for lim in (2., 1., .7, .5):
    z = q[q.dyaw.abs() < lim]; u = {r: v for r, v in z.groupby('run')}; b = [pool(pd.concat([u[r].iloc[rng.integers(0, len(u[r]), len(u[r]))] for r in rng.choice(list(u), len(u))])) for _ in range(2000)]
    print('장착각, 구간 양 끝 yaw 변화 < %.1f도: n %d, %.2f [%.2f, %.2f]' % (lim, len(z), pool(z), *np.quantile(b, [.025, .975])))
