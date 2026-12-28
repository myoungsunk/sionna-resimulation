"""Same RT with the mounting that MSK confirmed for the hardware (12-23): tag turned 180 deg (patch end to the front, connector to the rear), anchor connector toward -x (diag(-1,1,-1)),
anchor fed at the -45 port, tag log A = +45 port, B = -45 port. The stored F6 RT uses 0 deg, diag(1,-1,-1), +45 feed, A = -45. All combinations are shown."""
from scan import *; import scan as S
def sv(T, tagrot, aturn, feed, los=False):
    B = S.BK if feed == '+45' else S.BK[::-1]   # H() feeds with B[0]; fp() returns (second, first)
    return S.sval(T, S.INV, S.YAW, B, tilt=rz(tagrot), Ra=rz(aturn)@AR, los=los)
def j2(a): n, t, k, f, l = a; s = sv(T0, t, k, f, l); return dict(cond=n, tag=t, anchor=k, feed=f, los=l, **score(s)), s
if __name__ == '__main__':
    S.init(); T0 = pickle.load(open('/home/user/w/cause/base_trace.pkl', 'rb'))
    J = [(f'tag {t} anchor {k} feed {f}'+(' LoS' if l else ''), t, k, f, l) for l in (False, True) for t in (0, 180) for k in (0, 180) for f in ('+45', '-45')]
    with get_context('fork').Pool(4) as p: o = p.map(j2, J, chunksize=1)
    d = pd.DataFrame([dict(cond='MEASURED', **score(MS))]+[x[0] for x in o]); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/orientation.csv', index=False); np.savez('/home/user/w/cause/orient_s.npz', **{x[0]['cond']: x[1] for x in o})
    pd.set_option('display.width', 220); print(d.drop(columns=['curve', 'tag', 'anchor', 'feed', 'los']).round(3).to_string()); [print(c, k) for c, k in zip(d.cond[:9], d.curve[:9])]
