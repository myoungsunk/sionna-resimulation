"""Array elements (tag side, anchor side) and second tag positions in the confirmed-mounting RT. b5rt.py job... ; saves per epoch: ut (2) tag-frame direction cosines, ua (2) world direction cosines at the anchor, dr for D .16/.30 (RT error of the range difference), port, powers"""
import sys, time; _a = sys.argv; sys.argv = ['x']; sys.path.insert(0, '/home/user/w/v2/job'); from rtgen import *; import rtgen as RG; from rtrun import fpx; sys.argv = _a
C0 = 299792458.; d = C0/6.5e9/2; EL = np.array([[0, 0], [d, 0], [0, d]]); KW = 2*np.pi*g/C0
dirv = lambda th, ph: np.stack([np.sin(th)*np.cos(ph), np.sin(th)*np.sin(ph)], 1)
def h2(r, yaw, B): return chan(r, yaw, B)
def pose_(r, yaw, B):
    tau, an, J = r; E = np.einsum('nij,fnj->fni', J, P.field_world(B[1], rz(180)@AR, an[0], an[1]))*(6.5e9/g[:, None, None])*np.exp(-2j*np.pi*g[:, None]*tau)[..., None]
    h = np.stack([np.einsum('fni,fni->fn', P.field_world(b, rz(yaw+180), an[2], an[3]), E) for b in B], -1)     # f, path, port
    a = np.deg2rad(yaw); Rz = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); o = []
    n = len(g); w = np.hanning(n)[:, None]; T0 = np.fft.ifft(h.sum(1)*w, n=4*n, axis=0); W = np.abs(T0)**2; A = np.sqrt(W.sum(-1)); i = int(np.argmax(A >= .3*A.max())); q = int(np.argmax(W[i])); ker = np.exp(2j*np.pi*np.arange(n)*i/(4*n))*w[:, 0]
    for ang_, M in ((an[2:], Rz), (an[:2], np.eye(2))):
        u = dirv(*ang_); pr = u@M@EL.T                       # path x element projection, metres
        z = np.array([(ker[:, None]*h[..., q]*np.exp(1j*KW[:, None]*pr[:, e])).sum() for e in range(3)]); o += [np.angle(z[1]*np.conj(z[0]))/np.pi, np.angle(z[2]*np.conj(z[0]))/np.pi]
    return o+[q, W[i, 0], W[i, 1]]
def main(job):
    t0 = time.time(); x, y, yaw, _ = poses(job); B = [bank(n) for n in ('LP_plus45', 'LP_minus45')]; sc = RC.scene(); sol = rt.PathSolver(); O = np.full((len(x), 9), np.nan); CR = np.full((len(x), 4), np.nan); a = np.deg2rad(yaw)
    def lp(X, Y, fn):
        xy = np.c_[X, Y, np.full(len(X), .232)]; u, inv = np.unique(np.round(xy, 6), axis=0, return_inverse=True); inv = inv.ravel()
        for c in range(0, len(u), 500):
            tr = trace(sc, sol, u[c:c+500])
            for i in np.flatnonzero((inv >= c) & (inv < c+500)): fn(i, tr[inv[i]-c])
    def f0(i, r):
        if len(r[0]): O[i, :7] = pose_(r, yaw[i], B)
    lp(x, y, f0)
    for j, (D, s) in enumerate(((.16, 1), (.16, -1), (.30, 1), (.30, -1))):
        def f1(i, r):
            if len(r[0]): h = chan(r, yaw[i], B); k = [int(np.argmin(r[0]))]; h0 = chan((r[0][k], [z[k] for z in r[1]], r[2][k]), yaw[i], B); CR[i, j] = (fpx(h)[2]-fpx(h0)[2])/(4*len(g)*(g[1]-g[0]))*C0
        lp(x+s*D/2*np.cos(a), y+s*D/2*np.sin(a), f1)
    O[:, 7] = CR[:, 0]-CR[:, 1]; O[:, 8] = CR[:, 2]-CR[:, 3]; np.savez(f'/home/user/w/tr/b5_{job}.npz', O=O, CR=CR, x=x, y=y, yaw=yaw); dx, dy = x-5.3564, y; L = np.sqrt(dx**2+dy**2+1.568**2); e = [np.rad2deg(np.sqrt(np.nanmean((O[:, k]-v)**2))) for k, v in enumerate(((-dx*np.cos(a)-dy*np.sin(a))/L, (dx*np.sin(a)-dy*np.cos(a))/L, dx/L, dy/L))]
    print(job, len(x), 'rms direction cosine error (deg)', np.round(e, 2), 'medians', [np.rad2deg(np.nanmedian(np.abs(O[:, k]-v))).round(2) for k, v in enumerate(((-dx*np.cos(a)-dy*np.sin(a))/L, (dx*np.sin(a)-dy*np.cos(a))/L, dx/L, dy/L))], 'two-tag range diff error rms cm', np.round(100*np.sqrt(np.nanmean(O[:, 7:]**2, 0)), 1), round(time.time()-t0), 's', flush=True)
for j in sys.argv[1:]: main(j)
