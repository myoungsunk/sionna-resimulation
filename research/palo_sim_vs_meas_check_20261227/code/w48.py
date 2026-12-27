"""48 development routes, R1 with the 4A residual scaled by f (station model recalibrated the same way). Also f* that matches the measured residual on the two training drives. usage: w48.py step"""
import sys; sys.path.insert(0, __import__('os').environ['RERUN_CODE'])
import run48; from run48 import *
C=gen.fit(('Loop','B'),4,2); FS=(0,.5,.7,1.)
def match(j):
    r,f,i=j; c2={**C,'sd':C['sd']*f}; q=gen.slots(r); x,y=q.x.values,q.yaw.values; o=gen.generate(r,0,i,c2); M=calibrate(*synth(c2,'gen',i),ks=KS6 if f==0 else None)[0]; return dict(route=r,f=f,i=i,rms=rms(o.s.values-M.hs(x,y)),real=rms(q.s.values-M_C6.hs(x,y)))
def job(j):
    b,f,r=j; tag=f'dev{b:02d}_{f}'; sd=100000+1000*b+100*mr.FAMS.index(f)+r; U,tr,win,txn,t=inputs48(b,f,r); D=Drive(U,tr,win); q,pw=table(tag,tr,txn,t); x,yaw=q.x.values,q.yaw.values; L=[]; keep=gen.slots,gen.power
    for k in FS:
        c2={**C,'sd':C['sd']*k}; gen.slots=lambda *a:q; gen.power=lambda *a:pw
        try: o=gen.generate(tag,0,sd,c2)
        finally: gen.slots,gen.power=keep
        M,V,K,_=calibrate(*synth(c2,'gen',r),ks=KS6 if k==0 else None); X=np.c_[t,o.s.values,o.range_m.values]
        if k==0: H1=D.run(X,'H1')[:,0]; H0=D.run(X,'H0')[:,0]
        H=D.run(X,'H1')[:,0]; v=D.run(X,'fixed',M,V,K)[:,0]; w=D.run(X,'turn',M,V,K)[:,0]; L.append(dict(block=b,family=f,rep=r,f=k,H0=np.median(H0),H1=np.median(H),fixed=np.median(v),turn=np.median(w),gH1=np.median(H-v),gturn=np.median(v-w),rms=rms(o.s.values-M.hs(x,yaw)),dur=t[-1],dist=np.nansum(np.hypot(np.diff(tr[:,1]),np.diff(tr[:,2])))))
    return L
if __name__=='__main__':
    st=int(sys.argv[1]); J=[(b,f,r) for b in range(6) for f in mr.FAMS for r in range(0,20,st)]
    with ProcessPoolExecutor(4) as ex:
        m=pd.DataFrame(ex.map(match,[(r,f,i) for r in ('Loop','B') for f in (0,.5,.7,1.) for i in range(6)])); print(m.groupby(['route','f'])[['rms','real']].median().unstack().round(3))
        R=list(ex.map(job,J,chunksize=4))
    A=pd.DataFrame([v for r in R for v in r]); A.to_csv('w48.csv',index=False,float_format='%.6g'); g=A.groupby(['f','family','block']).mean(numeric_only=True).reset_index()
    print(g.groupby('f')[['H0','H1','fixed','turn','gH1','gturn','rms','dur','dist']].mean().round(3)); print('blocks gH1>0',(g.groupby(['f','block']).gH1.mean()>0).groupby('f').sum().to_dict(),'gturn>0',(g.groupby(['f','block']).gturn.mean()>0).groupby('f').sum().to_dict())
    print(g.groupby(['f','family']).gH1.mean().unstack().round(2)); print(g.groupby('family')[['dur','dist','H0','H1']].mean().round(2))
