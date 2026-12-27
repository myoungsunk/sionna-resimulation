"""Cut the three measured drives into windows as long as the 48 routes and score each window from its own start (truth + the usual 3 deg / 0.1 m seeds). real s + C6 vs 4A s + RT station model, same windows, measured range and motion."""
import sys; sys.path.insert(0, __import__('os').environ['RERUN_CODE'])
from run3 import *
TS=(27,50,108,140,214,284); NS=6
def job(j):
    r,T=j; z=gen.inputs(r); q=gen.slots(r); t=q.t.values; rg=q.rng.values; c=gen.fit(*SPL[r]); a,b,tap,_=gen.power(r,0); s0=np.where(tap,np.nan,ratio(a,b)); Mr=calibrate(*synth(c,'raw'),ks=KS6)[0]; L=[]
    G=[(gen.generate(r,0,i,c).s.values,calibrate(*synth(c,'gen',i))[:3]) for i in range(NS)]
    w0,w1=z['win']; st=np.arange(w0,w1-T,T/2 if T>60 else T)
    for a0 in st:
        try: D=Drive(z['U'],z['Tr'],(a0,a0+T))
        except Exception: continue
        if D.valid.sum()<10: continue
        X=lambda s:np.c_[t,s,rg]; H=D.run(X(s0),'H1')[:,0]; H0=D.run(X(s0),'H0')[:,0]; k=(t>=a0)&(t<=a0+T); turned=np.rad2deg(np.abs(D.U[:,2])[1:]*np.diff(D.U[:,0])).sum()
        def add(w,s,m,i=0): v=D.run(X(s),'fixed',*m)[:,0]; u=D.run(X(s),'turn',*m)[:,0]; L.append(dict(route=r,T=T,t0=a0-w0,world=w,i=i,H0=np.median(H0),H1=np.median(H),fixed=np.median(v),gH1=np.median(H-v),gturn=np.median(v-u),turned=turned))
        add('real',q.s.values,(M_C6,VS6,KS6)); add('R0',s0,(Mr,VS6,KS6))
        for i,(s,m) in enumerate(G): add('4A',s,m,i)
    return L
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(job,[(r,T) for T in TS for r in SPL]))
    A=pd.DataFrame([v for x in R for v in x]); A.to_csv('win.csv',index=False,float_format='%.6g')
    B=A.groupby(['route','T','t0','world']).mean(numeric_only=True).reset_index(); pd.set_option('display.width',220)
    g=B.groupby(['T','world']); t=g[['H0','H1','fixed','gH1','gturn']].mean(); t['n']=g.size(); t['share gH1>0']=g.gH1.apply(lambda v:(v>0).mean()); print(t.round(2))
    g=B.groupby(['route','world']); t=g[['H0','H1','fixed','gH1','gturn']].mean(); t['share']=g.gH1.apply(lambda v:(v>0).mean()); print(t.round(2))
