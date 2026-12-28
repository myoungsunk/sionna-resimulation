"""s from traced paths. syn.py sample tag... | <trace tag> set...: H at 257 frequencies from one trace; the 33-frequency case is every 8th of the same H. No Mitsuba here."""
import sys, pickle, time, os; os.environ['OPENBLAS_NUM_THREADS'] = '1'; import numpy as np, pandas as pd; from pathlib import Path; from multiprocessing import Pool
R = Path('/home/user/w/rt'); V = Path('/home/user/w/v'); sys.path.insert(0, str(R/'pc/P3/code/ref')); import pattern_apply as P
f = 6250.4e6+1.95e6*np.arange(257); AR = np.diag([1., -1., -1.]); rz = lambda d: np.array([[np.cos(np.deg2rad(d)), -np.sin(np.deg2rad(d)), 0], [np.sin(np.deg2rad(d)), np.cos(np.deg2rad(d)), 0], [0, 0, 1.]])
def bank(n):
    z = np.load(R/f'pv/{n}_bank.npz'); j = [int(np.argmin(abs(z['freqs_hz']-v))) for v in f]; assert np.abs(z['freqs_hz'][j]-f).max() < 1; return P.Bank(dict(theta_deg=z['theta_deg'], phi_deg=z['phi_deg'], e_theta=z['e_theta'][j], e_phi=z['e_phi'][j], freqs_hz=f))
def H(r, yaw, Jf=None, g=slice(None)):
    """r = (tau, angles, J at 6.5 GHz); Jf = (257, path, 3, 3) if given. returns (freq, 2)"""
    tau, an, J = r; q = f[g]; tx = P.field_world(B[1], rz(180)@AR, an[0], an[1], g); M = (np.einsum('nij,fnj->fni', J, tx)*(6.5e9/q[:, None, None])) if Jf is None else np.einsum('fnij,fnj->fni', Jf[g], tx); E = M*np.exp(-2j*np.pi*q[:, None]*tau)[..., None]
    return np.stack([np.einsum('fni,fni->f', P.field_world(b, rz(yaw+180), an[2], an[3], g), E) for b in B], -1)
def fp(h, zp=4, nmax=None):
    n = len(h); W = np.abs(np.fft.ifft(h*np.hanning(n)[:, None], n=zp*n, axis=0))**2; A = np.sqrt(W.sum(-1)); i = int(np.argmax(A >= .3*A.max())); return (W[i, 0]-W[i, 1])/(W[i, 0]+W[i, 1]), i/(zp*n*(f[1]-f[0])*(256/(n-1)))*1e9
s_of = lambda h: [*fp(h), *fp(h[::8])]
def job(a): k, yaw = a; return s_of(H(T_[k], yaw)) if len(T_[k][0]) else [np.nan]*4
B = None; T_ = None
def init(paths):
    global B, T_; T_ = paths
    B = [bank('LP_plus45'), bank('LP_minus45')]
def look(u, xy): d = {tuple(v): i for i, v in enumerate(np.round(u[:, :2], 6))}; return [d[tuple(v)] for v in np.round(xy, 6)]
if __name__ == '__main__':
    t = time.time(); m = sys.argv[1]
    if m == 'sample':
        S = pd.read_csv(V/'sample.csv')
        for tag in sys.argv[2:]:
            u, out = pickle.load(open(V/f'tr_{tag}.pkl', 'rb')); k = look(u, S[['x', 'y']].values); init(out[6.5e9])
            with Pool(4) as p: r = np.array(p.map(job, list(zip(k, S.yaw_deg)), chunksize=10))
            np.save(V/f's_{tag}.npy', r); print(tag, 'done', round(time.time()-t), 's', flush=True)
    else:
        u, out = pickle.load(open(V/f'tr_{m}.pkl', 'rb')); init(out[6.5e9])
        with Pool(4) as p:
            for n in sys.argv[2:]:
                z = np.load(R/f's2/{n}.npz'); k = look(u, np.c_[z['x'], z['y']]); r = np.array(p.map(job, list(zip(k, z['yaw'])), chunksize=20)); np.save(V/f'{m}_{n}.npy', r); print(n, 'max|ds| 33 vs stored %.2e' % np.nanmax(abs(r[:, 2]-z['s'])), 'rms 257-33 %.4f' % np.sqrt(np.nanmean((r[:, 0]-r[:, 2])**2)), round(time.time()-t), 's', flush=True)
