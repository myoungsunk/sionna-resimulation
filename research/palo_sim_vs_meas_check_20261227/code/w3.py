"""three measured drives: noise dose (4A residual scaled by f, station recalibrated the same way) and surrogates of the measured residual. usage: w3.py"""
import sys; sys.path.insert(0, __import__('os').environ['RERUN_CODE'])
from run3 import *
PS=['fixed','diag','turn','both']
def rr(D,t,s,rg,m,tag,e):
    X=np.c_[t,s,rg]; H=D.run(X,'H1')[:,0]; V={p:D.run(X,p,*m)[:,0] for p in PS}; f=V['fixed']
    return dict(**tag,rms=rms(e),H1=np.median(H),**{p:np.median(V[p]) for p in PS},gH1=np.median(H-f),**{'g_'+p:np.median(f-V[p]) for p in PS[1:]})
def job(j):
    r,i=j; z=gen.inputs(r); q=gen.slots(r); x,yaw=q.x.values,q.yaw.values; D=Drive(z['U'],z['Tr'],z['win']); t=q.t.values; c=gen.fit(*SPL[r]); a,b,tap,_=gen.power(r,0); s0=np.where(tap,np.nan,ratio(a,b)); L=[]
    Mr=calibrate(*synth(c,'raw'),ks=KS6)[0]; hr=Mr.hs(x,yaw); h6=M_C6.hs(x,yaw); real=q.s.values; e=real-h6; o1=gen.generate(r,0,i,c); RG=dict(real=q.rng.values,syn=o1.range_m.values)
    for rn,rg in RG.items():
        add=lambda w,s,m,h: L.append(rr(D,t,s,rg,m,dict(route=r,set=i,world=w,range=rn),s-h))
        cl=lambda v: np.clip(v,-1,1); MR=(Mr,VS6,KS6); M6=(M_C6,VS6,KS6)
        if i==0 or rn=='syn':
            add('real',real,M6,h6); add('perfect (s=RT station model)',np.where(np.isnan(real),np.nan,hr),MR,hr); add('R0 RT s',s0,MR,hr); add('RT + measured resid, in place',cl(s0+e),MR,hr); add('RTmodel + measured resid, in place',cl(hr+e),MR,hr)
        k=int(len(e)*(i+1)/21); es=np.roll(e,k); add('RT + measured resid, shifted',cl(s0+es),MR,hr); add('RTmodel + measured resid, shifted',cl(hr+es),MR,hr)
        for f in (0,.25,.5,.65,.8,1.):
            c2={**c,'sd':c['sd']*f}; o=gen.generate(r,0,i,c2); Mg,Vg,Kg,_=calibrate(*synth(c2,'gen',i)) if f else (*calibrate(*synth(c2,'gen',i),ks=KS6)[:2],KS6,0); hg=Mg.hs(x,yaw)
            add(f'4A x{f:g} refit',o.s.values,(Mg,Vg,Kg),hg); add(f'4A x{f:g} C6var',o.s.values,(Mg,VS6,KS6),hg)
    return L
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(job,[(r,i) for i in range(20) for r in SPL]))
    A=pd.DataFrame([v for r in R for v in r]); A.to_csv('w3.csv',index=False,float_format='%.6g')
    g=A.groupby(['range','world','route'],sort=False); T=g.median(numeric_only=True).drop(columns='set'); T['n']=g.size(); T['fixed_lo']=g.fixed.min(); T['fixed_hi']=g.fixed.max(); T['turn>0']=g.g_turn.apply(lambda v:(v>0).sum()); T['H1gain>0']=g.gH1.apply(lambda v:(v>0).sum())
    pd.set_option('display.width',250); print(T.round(2).to_string())
