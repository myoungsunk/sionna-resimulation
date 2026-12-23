"""K4: 가이드 2쪽의 네 수. sign_audit.py(ndimage.map_coordinates)와 무관하게 텐서곱 CubicSpline으로 계산."""
import numpy as np, pandas as pd, json
from pathlib import Path
from scipy.interpolate import CubicSpline, RegularGridInterpolator
P = Path(__file__).resolve().parents[3]; K = P/'stage4/kitcheck'
B = P/'stage0/src/repo/research/awpl_rotation_info_20261221/results'
d = pd.read_csv(B/'meas_drive_epochs.csv.gz'); g = pd.read_csv(B/'sim_grid_los.csv.gz').sort_values(['dx_m','dy_m','psi_deg'])
gx, gy, ga = (np.sort(g[c].unique()) for c in ('dx_m','dy_m','psi_deg'))
cube = lambda c: g[c].to_numpy().reshape(len(gx), len(gy), len(ga))
# 정의 확인: 공동 회전 미분 = 제자리 미분 + 앵커 중심 접선 이동 미분. 접선항은 s 격자의 중앙차분으로 직접 확인한다.
assert np.abs(cube('Hs_g')-cube('ds_dpsi')-cube('ds_dphi_tangential')).max() < 1.6e-4  # 표가 유효숫자 5자리로 반올림돼 있다
s = cube('s'); sx, sy = np.gradient(s, gx, axis=0), np.gradient(s, gy, axis=1)
X, Y = gx[:,None,None], gy[None,:,None]; tang = (X*sy-Y*sx)[1:-1,1:-1]; ref = cube('ds_dphi_tangential')[1:-1,1:-1]
r = np.corrcoef(tang.ravel(), ref.ravel())[0,1]; slope = (tang*ref).sum()/(ref*ref).sum()
psi_fd = np.rad2deg(np.roll(s,-1,2)-np.roll(s,1,2))/10; r2 = np.corrcoef(psi_fd.ravel(), cube('ds_dpsi').ravel())[0,1]
print(f'정의 확인: 접선항 상관 {r:.5f} 기울기 {slope:.4f}, ds/dpsi 5도 차분 상관 {r2:.5f}'); assert r > .99 and .95 < slope < 1.05 and r2 > .99
psi = np.rad2deg(d.psi.to_numpy()) % 360
def W(k, x, bc, wrap=False):
    e = np.eye(len(k)); 
    return CubicSpline(np.r_[k,360], np.vstack([e, e[:1]]), bc_type='periodic')(x) if wrap else CubicSpline(k, e, bc_type=bc)(x)
def count(q, h, t):
    m = (abs(q) > t) & (abs(h) > t); return int(m.sum()), int((q[m]*h[m] < 0).sum())
out = {}
for bc in ('clamped','not-a-knot'):
    wx, wy, wa = W(gx, d.dx, bc), W(gy, d.dy, bc), W(ga, psi, None, True)
    q, h = (np.einsum('ni,nj,nk,ijk->n', wx, wy, wa, cube(c), optimize=True) for c in ('Hs_g','ds_dpsi'))
    out[bc] = dict(all=count(q,h,0), gt01=count(q,h,.1), by_route={r: [count(q[m],h[m],0), count(q[m],h[m],.1)] for r in d.route.unique() for m in [(d.route==r).to_numpy()]})
lin = lambda c: RegularGridInterpolator((gx,gy,np.r_[ga,360]), np.concatenate([cube(c),cube(c)[:,:,:1]],2))(np.c_[d.dx,d.dy,psi])
q, h = lin('Hs_g'), lin('ds_dpsi'); out['trilinear'] = dict(all=count(q,h,0), gt01=count(q,h,.1))
q, h = d.Hg_LoS.to_numpy(), d.dpsi_LoS.to_numpy(); out['epochs_csv_LoS_columns'] = dict(all=count(q,h,0), gt01=count(q,h,.1))
print(json.dumps(out, ensure_ascii=False, indent=1)); (K/'k4_sign.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
assert out['clamped']['all'] == (8474, 335) and out['clamped']['gt01'] == (6774, 2)
print('K4 PASS: 8474 / 335 / 6774 / 2')
