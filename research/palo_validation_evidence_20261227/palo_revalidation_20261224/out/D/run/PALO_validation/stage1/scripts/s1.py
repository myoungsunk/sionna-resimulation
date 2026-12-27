"""Stage 1 공통 래퍼. 저장소 ffd_los.py 를 고치지 않고 태그 각도와 주파수 표본 수, 패턴 보간 차수만 바꾼다.
규약: 앵커 고정(gamma_offset_deg=0), 태그 입력만 psi+deg2rad(tag_deg), R 은 0도 장착의 C6 대각 분산."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
from scipy.ndimage import spline_filter1d
V = Path(__file__).resolve().parents[2]; S1 = V/'stage1'; O1 = S1/'out'; CACHE = S1/'cache'; ST0 = V/'stage0/out'
CODE = V/'stage0/src/repo/research/awpl_rotation_info_20261221/code'; BANK = Path(r'D:\SLAM_bot\artifacts\AWPL_STATION_SWEEP_EQ5_20261209_git')
sys.path[:0] = [str(CODE), str(V/'stage0/scripts')]
import ffd_los as F
from lib import load, metrics, ROUTES, CAND, KIT   # stage0 의 독립 구현 (읽기만; lib.OUT 은 쓰지 않는다)
ALL = np.arange(0, 360, 2.5); D = np.deg2rad(.5)
_bilinear = F._interp

def sub(name, n):
    """n = 33/65/129/257 개 주파수. 257 은 원본 파일 그대로."""
    src = BANK/f'{name}_bank.npz'; p = CACHE/f'{name}_{n}.npz'
    if n == 257: return src
    if not p.exists():
        z = np.load(src); k = 256//(n-1); e = z['e_theta'][::k]; assert len(e) == n
        np.savez(p, theta_deg=z['theta_deg'], phi_deg=z['phi_deg'], freqs_hz=z['freqs_hz'][::k], e_theta=e, e_phi=z['e_phi'][::k])
    return p

PAD = 16
def _prep(b, order):
    """극점을 넘는 연장 E(-th,ph) = -E(th,ph+180) 과 phi 주기 연장 뒤 B-spline 계수."""
    out = []
    for E in (b['Et'], b['Ep']):
        E = E[:, :, :360]; assert E.shape[1:] == (181, 360)
        f = -np.roll(E, 180, 2); E = np.concatenate([f[:, PAD:0:-1], E, f[:, -2:-PAD-2:-1]], 1)
        E = np.concatenate([E[:, :, -PAD:], E, E[:, :, :PAD]], 2).astype(complex)
        for ax in (1, 2): E = spline_filter1d(E.real, order, ax, mode='mirror')+1j*spline_filter1d(E.imag, order, ax, mode='mirror')
        out.append(E)
    return out

def _w(f, order):
    from scipy.interpolate import BSpline
    m = (order-1)//2; B = BSpline.basis_element(np.arange(order+2)-(order+1)/2, extrapolate=False)
    o = np.arange(-m, m+2); return o, np.nan_to_num(B(f[None]-o[:, None]))

def smooth(order):
    def g(b, th, ph):
        c = b.get(order)
        if c is None: c = b[order] = _prep(b, order)
        t = np.rad2deg(th)+PAD; p = (np.rad2deg(ph)+180) % 360+PAD; i, j = np.floor(t).astype(int), np.floor(p).astype(int)
        o, wt = _w(t-i, order); _, wp = _w(p-j, order)
        return [sum(E[:, i+o[a], j+o[k]]*(wt[a]*wp[k]) for a in range(len(o)) for k in range(len(o))) for E in c]
    return g

def model(n=33, order=1):
    F._interp = _bilinear if order == 1 else smooth(order)   # 프로세스마다 보간 하나만 쓴다
    return F.LoSModel(sub('LP_plus45', n), sub('LP_minus45', n))

def rot(dx, dy, a): return dx*np.cos(a)-dy*np.sin(a), dx*np.sin(a)+dy*np.cos(a)
def S(M, x, y, psi, tag=0., g=0.): return M.s(x, y, psi+np.deg2rad(tag), gamma_offset_deg=g, chunk=2000)
def q_joint(M, x, y, psi, tag=0., e=D):
    (x1, y1), (x2, y2) = rot(x-F.AX, y-F.AY, e), rot(x-F.AX, y-F.AY, -e)
    return (S(M, F.AX+x1, F.AY+y1, psi+e, tag)-S(M, F.AX+x2, F.AY+y2, psi-e, tag))/(2*e)
def h_psi(M, x, y, psi, tag=0., e=D): return (S(M, x, y, psi+e, tag)-S(M, x, y, psi-e, tag))/(2*e)
def u_gamma(M, x, y, psi, tag=0., e_deg=.5): return (S(M, x, y, psi, tag+e_deg)-S(M, x, y, psi, tag-e_deg))/(2*np.deg2rad(e_deg))
def rms(v): return float(np.sqrt(np.mean(np.square(v))))
def signed(a): return (np.asarray(a)+180) % 360-180
