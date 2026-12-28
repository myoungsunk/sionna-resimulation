"""Geometry-constrained 2-path fit: second path fixed at the floor-reflection delay from GT position."""
import pickle,sys,numpy as np,pandas as pd
from scipy.optimize import least_squares
from multiprocessing import Pool
sys.argv=['x','sym']; exec(open('dec.py').read().split("if __name__")[0])
Ts=1/(2*499.2e6)*1e9
def one2(r):
    rho=np.hypot(r['dx'],r['dy']); fl=(np.sqrt(rho**2+2.032**2)-np.sqrt(rho**2+1.568**2))/0.299792458/Ts   # taps
    Y=[];N=[];S2=[];tau0=[];ty=[]
    for q in r['P']:
        i0=int(np.floor(q['fp'])); c=q['c']/q['rxpacc']; n=np.arange(i0-PRE,i0+POST+1)
        Y.append(c[n]); N.append(n.astype(float)); S2.append(np.mean(np.abs(c[i0-80:i0-20])**2)); tau0.append(q['fp']+1.5); ty.append(q['type'][0])
    s2=np.mean(S2); out=dict(txn=r['txn'],dx=r['dx'],rho=rho)
    for nm,L,fix in (('L1',1,None),('G2',2,fl)):
        def f(th):
            res=[];A=[]
            for p in range(3):
                ds=[0] if L==1 else [0,fix]
                G=np.stack([g(N[p]-th[p]-d) for d in ds],1); a,*_=np.linalg.lstsq(G,Y[p],rcond=None); r_=Y[p]-G@a; res.append(r_); A.append(a)
            r_=np.concatenate(res); return np.r_[r_.real,r_.imag],A
        sol=least_squares(lambda th:f(th)[0],np.array(tau0),bounds=(np.array(tau0)-3,np.array(tau0)+3))
        _,A=f(sol.x); out['chi2_'+nm]=np.sum(sol.fun**2)/(s2/2)/len(sol.fun)
        pa=np.mean([abs(A[i][0])**2 for i in range(3) if ty[i]=='A']); pb=np.mean([abs(A[i][0])**2 for i in range(3) if ty[i]=='B'])
        out['s_'+nm]=(pa-pb)/(pa+pb)
        if L==2: out['r2']=np.mean([abs(A[i][1])/abs(A[i][0]) for i in range(3)])
    return out
if __name__=='__main__':
    R=pickle.load(open('cir_C2.pkl','rb'))['R']
    with Pool(4) as P: O=P.map(one2,R,chunksize=16)
    pd.DataFrame(O).to_csv('geo_sym.csv',index=False); print('done')
