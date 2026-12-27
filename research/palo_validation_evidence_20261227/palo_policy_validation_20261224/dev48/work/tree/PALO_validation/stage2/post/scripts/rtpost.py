"""PALO Stage 2 레인 P: 경로별 trace -> 태그 각도별 관측. 새 RT 없음.

기존 구현을 그대로 쓴다: 패턴 적용 pattern_apply.py, 직접파 모델 ffd_los.py(stage1/s1.py), 첫 경로 rt_drive.py 의 fp_obs.
태그 회전: 수신 안테나 회전 = Rz(yaw) @ Rz(gamma). 경로 기하(J, tau, 각도)는 그대로 둔다 (태그가 안테나 중심을 축으로 돈다는 가정).
"""
import os
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[v] = "1"
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd

V = Path(__file__).resolve().parents[3]; POST = V/'stage2/post'; REPO = V.parent
sys.path[:0] = [str(V/'stage1/scripts'), str(REPO/'research/pol_heading_causal_20261221/P3/code/ref')]
import pattern_apply as P
import s1

TAGS = [0, 17.5, 20, 22.5, 25, 27.5, 45, -17.5, -20, -22.5, -25, -27.5, -45]
DUP = ['dup_kept', 'dup1_removed', 'dup_removed']   # 제거 없음 / 1회 반사 중복만 제거 / 다중 반사까지 전부 제거
VAR = [('direct', 'na')]+[(p, d) for p in ('first', 'total') for d in DUP]; NG = 1+len(DUP)   # (처리, 중복). 앞 NG 개는 첫 샘플을 쓰는 변형이고 순서가 그룹과 같다
ANCHOR_ROT = np.diag([1., -1., -1.]); C0 = 299792458.; REAR0, LAT0 = 2.0476936631970295, 0.00571432716697462   # ROT/code/common.py:16
DPSI = .5   # deg, 헤딩 미분의 차분 간격 (계획서 지표 3)


def rz(deg):
    a = np.deg2rad(deg); c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])


def fp_obs(H):
    """rt_drive.py fp_obs 와 같은 계산. H (..., freq, 포트[LP+45=A, LP-45=B]), TX0. s 외에 P_A, P_B, 샘플 번호도 돌려준다."""
    n = H.shape[-2]; Pw = np.abs(np.fft.ifft(H*np.hanning(n)[:, None], n=4*n, axis=-2))**2
    A = np.sqrt(Pw.sum(-1)); i = np.argmax(A >= .3*A.max(-1, keepdims=True), -1); p = np.take_along_axis(Pw, i[..., None, None], -2)[..., 0, :]
    return p[..., 0], p[..., 1], i


def duplicates(tau, ev, ob, present):
    """P4/code/paths_core.py 의 규칙: 같은 면 순서, 지연 차 1 ps 미만, 공통 주파수 노드가 있으면 뒤 경로를 중복으로 본다."""
    d = np.zeros(len(tau), bool); key = [tuple((int(a), int(b)) for a, b in zip(e, o) if a) for e, o in zip(ev, ob)]
    for a in range(len(tau)):
        d[a] = any(key[a] == key[b] and abs(tau[a]-tau[b])*1e9 < 1e-3 and (present[:, a] & present[:, b]).any() for b in range(a))
    return d


def segments(path, bins):
    """trace -> [(출력 주파수 번호, tau, ang, J, 마스크(경로, [direct, full, nodup1, nodup]))]. 적응형과 257개 개별 추적 형식을 모두 읽는다."""
    with np.load(path) as z: a = {k: z[k] for k in z.files}
    f0 = 6250.4e6+1.95e6*np.arange(257); out = []
    def mask(tau, ev, ob, pr):
        los = (ev == 0).all(1); assert los.sum() == 1 and pr[:, los].all(), f'{path}: direct path'
        dup = duplicates(tau, ev, ob, pr); assert not dup[los].any(); return np.stack([los, np.ones_like(los), ~(dup & ((ev != 0).sum(1) == 1)), ~dup], 1).astype(float)
    if 'bin_path_offsets' not in a:
        J = P.interp_jones(a['jones'], a['node_freq_hz'], f0, a['present'])[bins]
        return [(np.arange(len(bins)), a['tau'], a['ang'], J, mask(a['tau'], a['interactions'], a['objects'], a['present']))]
    o = a['bin_path_offsets']; assert np.allclose(a['node_freq_hz'], f0, rtol=0, atol=1e-3)
    for k, b in enumerate(bins):
        s = slice(o[b], o[b+1]); t = a['tau'][s]
        out.append((np.array([k]), t, a['ang'][s].T, a['jones'][s][None], mask(t, a['interactions'][s], a['objects'][s], np.ones((1, len(t)), bool))))
    return out


def channel(seg, banks, rots, nf, tx=(0,)):
    """H (회전, 그룹[direct, full, nodup1, nodup], freq, RX 포트, TX 포트)."""
    H = np.zeros((len(rots), NG, nf, 2, len(tx)), complex)
    for k, tau, ang, J, m in seg:
        f = banks[0].freqs_hz[k]; w = None if len(k) == nf else k; ph = np.exp(-2j*np.pi*f[:, None]*tau)
        E = np.einsum('fnij,tfnj,fn->tfni', J, np.stack([P.field_world(banks[t], ANCHOR_ROT, ang[0], ang[1], w) for t in tx]), ph)
        for r, R in enumerate(rots):
            for q in range(2):
                h = np.einsum('fni,tfni->tfn', P.field_world(banks[q], R, ang[2], ang[3], w), E); H[r][:, k, q] = np.moveaxis(h@m, 0, -1).transpose(1, 0, 2)
    return H


G = {}
def init(nfreq):
    M = s1.F.LoSModel(s1.sub('LP_plus45', 257), s1.sub('LP_minus45', 257)); k = 256//(nfreq-1); f = 6250.4e6+1.95e6*np.arange(257)
    G['banks'] = [P.Bank(dict(theta_deg=np.rad2deg(b['th']), phi_deg=np.rad2deg(b['ph']), e_theta=b['Et'][::k], e_phi=b['Ep'][::k], freqs_hz=f[::k])) for b in (M.bp, M.bm)]
    G['bins'] = np.arange(0, 257, k); assert len(G['bins']) == nfreq
    M.bp, M.bm = ({**b, 'Et': b['Et'][::k], 'Ep': b['Ep'][::k]} for b in (M.bp, M.bm)); G['M'] = M


def one(job):
    path, xyz, yaw, tags, anchor = job; seg = segments(path, G['bins']); nf = len(G['bins'])
    los = seg[0][4][:, 0] > 0; err = abs(C0*seg[0][1][los][0]-np.linalg.norm(np.subtract(xyz, anchor))); assert err < 1e-3, (path, 'pose/trace mismatch', err)
    rots = [rz(yaw+d)@rz(g) for g in tags for d in (0, -DPSI, DPSI)]
    H = channel(seg, G['banks'], rots, nf)[..., 0].reshape(len(tags), 3, NG, nf, 2)           # tag, yaw 차분, 그룹, freq, 포트
    pa, pb, i = fp_obs(H); tot = (np.abs(H)**2).mean(-2)
    PA, PB = (np.concatenate([p, tot[..., 1:, q]], -1) for q, p in enumerate((pa, pb)))
    return PA, PB, i, tot[:, 0, 0], int((seg[0][4][:, 3] == 0).sum()), len(seg[0][1]), int((seg[0][4][:, 2] == 0).sum())


def model(job):
    """직접파 모델: s, 공동 회전 미분 q, 헤딩 미분 h. (자세,) 배열 하나와 태그 각도 하나."""
    x, y, psi, g = job; M = G['M']; return s1.S(M, x, y, psi, g), s1.q_joint(M, x, y, psi, g), s1.h_psi(M, x, y, psi, g)


def synth(trace, d, tags=TAGS, nfreq=257, anchor=(5.3586, .0156, 1.8), workers=10):
    """d: trace_file, x_map_m, y_map_m, z_m, yaw_deg 열이 있는 자세 표. 반환: 배열 사전 (자세, 태그, ...)."""
    x, y, psi = d.x_map_m.values-REAR0, d.y_map_m.values-LAT0, np.deg2rad(d.yaw_deg.values)
    J = [(Path(trace)/r.trace_file, (r.x_map_m, r.y_map_m, r.z_m), r.yaw_deg, tags, anchor) for r in d.itertuples()]
    with ProcessPoolExecutor(workers, initializer=init, initargs=(nfreq,)) as ex:
        R = list(ex.map(one, J, chunksize=10)); c = np.array_split(np.arange(len(d)), max(1, len(d)//400))
        Q = list(ex.map(model, [(x[k], y[k], psi[k], g) for g in tags for k in c]))
    m = [np.stack([np.concatenate([Q[a*len(c)+b][j] for b in range(len(c))]) for a in range(len(tags))], 1) for j in range(3)]
    PA, PB, tap = (np.stack([r[j] for r in R]) for j in range(3))      # (자세, 태그, yaw[0,-,+], 변형 7 또는 그룹 4)
    with np.errstate(all='ignore'): s = (PB-PA)/(PA+PB)
    bad = lambda p: ~np.isfinite(p) | (p <= 0)
    fail = np.where(bad(PA) & bad(PB), 'no_signal', np.where(bad(PA) | bad(PB), 'port_missing', ''))[:, :, 0].astype('<U24')
    fail[..., :NG] = np.where((fail[..., :NG] == '') & (tap[:, :, 0] == 0), 'first_path_undetected', fail[..., :NG])   # 0번 샘플이면 문턱을 넘는 순간이 없다
    # Pdir_tot: 직접파만의 대역 평균 전력 (자세, 태그, 포트). P1(b) 원인 진단용이며 세 처리에 들지 않는다
    return dict(tags=np.array(tags, float), s=s[:, :, 0], s_m=s[:, :, 1], s_p=s[:, :, 2], PA=PA[:, :, 0], PB=PB[:, :, 0], tap=tap, fail=fail,
                n_dup=np.array([r[4] for r in R]), n_path=np.array([r[5] for r in R]), n_dup1=np.array([r[6] for r in R]), Pdir_tot=np.stack([r[3] for r in R]), s_mod=m[0], q_mod=m[1], h_mod=m[2])
