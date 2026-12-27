"""F5 관측: 기존 trace 에 태그 각도 gamma+zeta 를 적용한 첫 경로 s (중복 전부 제거). 새 RT 없음. 도구는 stage2/post/scripts/rtpost.py."""
import sys; sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'stage2/post/scripts'))
from rtpost import *
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
ZETA = [-2, -1, -.5, .5, 1, 2]
def job(j):
    path, yaw, tags = j; seg = segments(path, G['bins']); nf = len(G['bins'])
    seg = [(k, t, a, J, m[:, 3:]) for k, t, a, J, m in seg]; H = np.zeros((len(tags), 1, nf, 2), complex)
    for k, tau, ang, J, m in seg:   # rtpost.channel 과 같은 식, 그룹만 nodup 하나
        f = G['banks'][0].freqs_hz[k]; w = None if len(k) == nf else k; E = np.einsum('fnij,fnj,fn->fni', J, P.field_world(G['banks'][0], ANCHOR_ROT, ang[0], ang[1], w), np.exp(-2j*np.pi*f[:, None]*tau))
        for r, g in enumerate(tags):
            for q in range(2): H[r, 0, k, q] = np.einsum('fni,fni->fn', P.field_world(G['banks'][q], rz(yaw)@rz(g), ang[2], ang[3], w), E)@m[:, 0]
    a, b, i = fp_obs(H); return ((b-a)/(a+b))[:, 0]
if __name__ == '__main__':
    r = sys.argv[1]; lim = int(sys.argv[2]) if len(sys.argv) > 2 else None; s, _, c = C.observations(r); T = V/'stage2/loop_rt/trace' if r == 'Loop' else V.parent/'research/pol_heading_causal_20261221/P4/server_trace/rt1/trace'
    k = np.flatnonzero(c.rt & c.in_window & c.s_meas_finite)[:lim]; tags = [0, -22.5]+[g+z for g in TAGS for z in ZETA]
    yaw = np.rad2deg(C.truth(r, c.t.values)[2]); J = [(T/c.trace_file[i], yaw[i], tags) for i in k]
    with ProcessPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 13, initializer=init, initargs=(257,)) as ex: R = np.stack(list(ex.map(job, J, chunksize=8)))
    d = np.abs(R[:, :2]-s[k][:, [0, TAGS.index(-22.5)]]).max(); print(r, len(k), '0도와 -22.5도 재계산 차이', d); assert d < 1e-9
    if lim is None:
        o = np.full((len(c), 13, 6), np.nan); o[k] = R[:, 2:].reshape(-1, 13, 6); np.savez_compressed(C.CACHE/f'f5_{r}.npz', s=o, tags=TAGS, zeta=ZETA, t=c.t.values)
