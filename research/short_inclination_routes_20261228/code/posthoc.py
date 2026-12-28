"""POST HOC (after seeing that s hurts on the 1 m line driven back and forth): kappa summed over the whole drive instead of 30 s. Same routes, same random numbers; only kappa differs. posthoc.py part nparts"""
import sys; import run; from run import *; import mc
def cf(cal, U, ts, tr): ps, pr = Path_(U, ts, len(ts)-1), Path_(U, tr, len(tr)-1); kr = pr.kappa(FR); return [kern.cfg({**c, 'b0': C22['b0'], 'b1': C22['b1'], 'vr': C22['vr'], 'kr': kr, 'ks': ps.kappa(f)}) for c, f in cal]
if __name__ == '__main__':
    p, m = map(int, sys.argv[1:3]); run.CAL1 = calw1(SW, range(NJ)); run.cfgs = cf; W = [(k, i, 'A2') for i, k in enumerate(N) if k[0] == 'A' and abs(float(k.split('_')[1])) in (0, 7.5, 45, 37.5, 90, 82.5)][p::m]; R = []
    for w in W: R += one(*w)
    pd.DataFrame(R).to_csv(f'/home/user/w/res/ph_{p}.csv', index=False)
