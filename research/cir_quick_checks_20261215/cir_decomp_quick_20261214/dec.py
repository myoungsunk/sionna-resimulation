"""Quick VarPro decomposition: A1, B, A2 jointly; shared relative delays, per-probe offsets (delta12 = tau_B - tau_A); L=1..3 by BIC."""
import pickle,sys,numpy as np
from scipy.optimize import least_squares
from multiprocessing import Pool
TM=sys.argv[1] if len(sys.argv)>1 else 'sym'
T=pickle.load(open('tmpl.pkl','rb')); U=T['U']; pk=T['pk']
gf=(T['gsym'] if TM=='sym' else (T['g']*np.exp(-1j*np.angle(T['g'][pk]))).real)/ (T['gsym'][pk] if TM=='sym' else abs(T['g'][pk]))
xf=(np.arange(len(gf))-pk)/U                        # template on fine grid, peak at 0
SUP=6.0 if TM=='sym' else 9.0
def g(t): 
    v=np.interp(t,xf,gf,left=0,right=0); return np.where(np.abs(t)<SUP,v,0)
PRE,POST=3,7          # window fp-3 .. fp+7 taps
def fit(Y,N,th,L):
    tau=th[:3]; dts=np.r_[0,th[3:3+L-1]]
    res=[];A=[]
    for p in range(3):
        G=np.stack([g(N[p]-tau[p]-d) for d in dts],1)
        a,*_=np.linalg.lstsq(G,Y[p],rcond=None); r=Y[p]-G@a; res.append(r); A.append(a)
    r=np.concatenate(res); return np.r_[r.real,r.imag],A
def one(r):
    Y=[];N=[];S2=[];tau0=[]
    for q in r['P']:
        i0=int(np.floor(q['fp'])); c=q['c']/q['rxpacc']; n=np.arange(i0-PRE,i0+POST+1)
        Y.append(c[n]); N.append(n.astype(float)); S2.append(np.mean(np.abs(c[i0-80:i0-20])**2)); tau0.append(q['fp']+1.5)
    s2=np.mean(S2); nr=2*sum(len(y) for y in Y); out=dict(txn=r['txn'],dx=r['dx'],dy=r['dy'])
    best=None
    for L in (1,2,3):
        cands=[]
        if L==1: starts=[np.array(tau0)]
        else:
            prev=out[f'th{L-1}']; starts=[np.r_[prev,d] for d in np.arange(0.4,5.01,0.3)]
        for st in starts:
            lo=np.r_[np.array(tau0)-3,[0.2]*(L-1)]; hi=np.r_[np.array(tau0)+3,[6.0]*(L-1)]
            st=np.clip(st,lo+1e-6,hi-1e-6)
            sol=least_squares(lambda th: fit(Y,N,th,L)[0],st,bounds=(lo,hi),x_scale=1.0,max_nfev=200)
            cands.append((np.sum(sol.fun**2),sol.x))
        rss,th=min(cands,key=lambda z:z[0])
        if L>1:   # sort extra paths by delay
            o=np.argsort(th[3:]); th=np.r_[th[:3],th[3:][o]]
        _,A=fit(Y,N,th,L); k=3+(L-1)+6*L
        bic=rss/(s2/2)+k*np.log(nr)
        out[f'th{L}']=th; out[f'A{L}']=A; out[f'bic{L}']=bic; out[f'rss{L}']=rss
    out['s2']=s2; out['L']=int(np.argmin([out['bic1'],out['bic2'],out['bic3']])+1)
    # fp-based powers (uncorrected linear) and CIR3 sanity
    pf=[(q['f'][0]**2+q['f'][1]**2+q['f'][2]**2)/q['rxpacc']**2 for q in r['P']]
    out['pf']=pf; out['fp_unc']=[q['fp_unc'] for q in r['P']]; out['fp']=[q['fp'] for q in r['P']]; out['snr_db']=10*np.log10(np.max(np.abs(Y[0])**2)/s2)
    return out
if __name__=='__main__':
    R=pickle.load(open('cir_C2.pkl','rb'))['R']
    with Pool(4) as P: O=P.map(one,R,chunksize=8)
    pickle.dump(O,open(f'dec_{TM}.pkl','wb')); print('done',len(O))
