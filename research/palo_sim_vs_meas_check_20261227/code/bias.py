"""three drives: 4A residual scaled to the measured size (f per drive), with and without the per-set port bias draw; fixed / turn / H1"""
import sys; sys.path.insert(0, __import__('os').environ['RERUN_CODE'])
from run3 import *
F=dict(Loop=.8,B=.7,Zigzag=.45)
def job(j):
    r,i=j; z=gen.inputs(r); q=gen.slots(r); x,yaw=q.x.values,q.yaw.values; D=Drive(z['U'],z['Tr'],z['win']); t=q.t.values; c=gen.fit(*SPL[r]); L=[]
    for f in (1.,F[r]):
        for bs in (1,0):
            c2={**c,'sd':c['sd']*f,'bias_sd':c['bias_sd']*bs}; o=gen.generate(r,0,i,c2); M=calibrate(*synth(c2,'gen',i))[:3]; e=o.s.values-M[0].hs(x,yaw)
            X=np.c_[t,o.s.values,q.rng.values]; v=D.run(X,'fixed',*M)[:,0]; u=D.run(X,'turn',*M)[:,0]; H=D.run(X,'H1')[:,0]; L.append(dict(route=r,i=i,f='1' if f==1 else 'matched',bias=bs,rms=rms(e),mean=np.nanmean(e),fixed=np.median(v),turn=np.median(u),gH1=np.median(H-v),gturn=np.median(v-u)))
    return L
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: A=pd.DataFrame([v for x in ex.map(job,[(r,i) for i in range(20) for r in SPL]) for v in x])
    A.to_csv('bias.csv',index=False,float_format='%.6g'); g=A.groupby(['route','f','bias']); T=g[['rms','fixed','turn','gH1','gturn']].median(); T['sd(mean e)']=g['mean'].std(); T['lo']=g.fixed.min(); T['hi']=g.fixed.max(); T['turn_lo']=g.gturn.min(); T['turn_hi']=g.gturn.max(); print(T.round(3))
    print({r:gen.fit(*SPL[r])['bias_sd'].round(2).tolist() for r in SPL})
