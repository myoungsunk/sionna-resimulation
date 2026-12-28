"""first-path powers with the OLD mounting (tag yaw without 180, anchor diag(1,-1,-1)); only for the comparison with the stored RT."""
from rt_s_confirmed import *
def power_old(sc, xyz, yaw):
    B = [bank(n) for n in ('LP_plus45', 'LP_minus45')]; sol = rt.PathSolver(); u, inv = np.unique(np.round(xyz, 6), axis=0, return_inverse=True); inv = inv.ravel(); t = trace(sc, sol, u); a = np.zeros(len(yaw)); b = a.copy()
    for i in range(len(yaw)): tau, an, J = t[inv[i]]; E = np.einsum('nij,fnj->fni', J, P.field_world(B[0], AR, an[0], an[1]))*(6.5e9/g[:, None, None])*np.exp(-2j*np.pi*g[:, None]*tau)[..., None]; b[i], a[i] = fp(np.stack([np.einsum('fni,fni->f', P.field_world(q, rz(yaw[i]), an[2], an[3]), E) for q in B], -1)[..., ::-1])
    return a, b
