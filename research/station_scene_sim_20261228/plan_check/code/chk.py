import sys, pickle, time, numpy as np, pandas as pd
from pathlib import Path
sys.path.insert(0, str(Path.home()/'w/x')); import pattern_apply as P
W = Path.home()/'w'; f = 6250.4e6+1.95e6*np.arange(257)
def bank(n):
    z = np.load(W/f's/pv/{n}_bank.npz', allow_pickle=False); print(n, {k: z[k].shape for k in z.files}); return z
def load(n, k=8):
    z = bank(n); th, ph = z['theta_deg'], z['phi_deg']; fr = z['freqs_hz']; j = [int(np.argmin(abs(fr-v))) for v in f[::k]]; print(np.abs(fr[j]-f[::k]).max())
    return P.Bank(dict(theta_deg=th, phi_deg=ph, e_theta=z['e_theta'][j], e_phi=z['e_phi'][j], freqs_hz=f[::k]))
def fp_obs(H):
    n = H.shape[-2]; Pw = np.abs(np.fft.ifft(H*np.hanning(n)[:, None], n=4*n, axis=-2))**2; A = np.sqrt(Pw.sum(-1)); i = np.argmax(A >= .3*A.max(-1, keepdims=True), -1); p = np.take_along_axis(Pw, i[..., None, None], -2)[..., 0, :]; return p[..., 0], p[..., 1]
rz = lambda d: np.array([[np.cos(np.deg2rad(d)), -np.sin(np.deg2rad(d)), 0], [np.sin(np.deg2rad(d)), np.cos(np.deg2rad(d)), 0], [0, 0, 1.]])
AR = np.diag([1., -1., -1.])
def chan(r, yaws, B, tx, k, los=False):
    g = f[::k]; J, tau, an = r['J'], r['tau'], r['ang']
    if los: m = (r['ev'] == 0).all(1); J, tau, an = J[m], tau[m], [x[m] for x in an]
    E = np.einsum('nij,fnj->fni', J, P.field_world(B[tx], AR, an[0], an[1]))*(6.5e9/g[:, None, None])*np.exp(-2j*np.pi*g[:, None]*tau)[..., None]
    return np.stack([np.stack([np.einsum('fni,fni->f', P.field_world(b, rz(y), an[2], an[3]), E) for b in B], -1) for y in yaws])
if __name__ == '__main__':
    k = 8; B = [load(n, k) for n in ('LP_plus45', 'LP_minus45')]; q = pickle.load(open(W/'sweep_trace.pkl', 'rb')); D = pd.read_csv(W/'s/rf/POSES.csv'); H = np.load(W/'s/rf/H_full.npy', mmap_mode='r'); print(H.shape); t = time.time(); e = []; eH = []
    for u, r in zip(q['u'].itertuples(), q['r']):
        i = np.flatnonzero((D.x_m == u.x_m) & (D.y_m == u.y_m)); h = chan(r, D.yaw_deg.values[i], B, 0, k); h0 = np.asarray(H[i][:, ::k, :, 0]); eH.append(np.linalg.norm(h-h0)/np.linalg.norm(h0))
        s = lambda h: (lambda a, b: (b-a)/(a+b))(*fp_obs(h)); hf = np.asarray(H[i][:, :, :, 0]); e.append(np.c_[s(h), s(h0), s(hf)])
    e = np.concatenate(e); print('rel H err per position', np.round(eH, 3)); d = e[:, 0]-e[:, 1]; print('s: cloud vs stored, same 33 bins rms', d.std(), abs(d).max(), '; vs stored 257 bins', np.sqrt(np.mean((e[:, 0]-e[:, 2])**2)), 'corr', np.corrcoef(e[:, 0], e[:, 2])[0, 1], 'time', time.time()-t)
