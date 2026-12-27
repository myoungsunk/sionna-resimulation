"""s residual against the station model each world is read with: size, packet-to-packet jump, correlation, bias, missing; real vs R0 vs 4A."""
import sys; sys.path.insert(0, __import__('os').environ['RERUN_CODE'])
from run3 import *
def st(e, turn, miss):
    e=np.asarray(e,float); d=np.diff(e); a=gen.acf(e,60); i=np.flatnonzero(a<np.exp(-1))
    return dict(rms=rms(e),mean=np.nanmean(e),sd=np.nanstd(e),jump=np.nanstd(d)/np.sqrt(2),lag1=a[1],lag10=a[10],lag30=a[30],rms_turn=rms(e[turn]),rms_str=rms(e[~turn]),miss=miss)
L=[]
for r in SPL:
    z=gen.inputs(r); q=gen.slots(r); x,yaw=q.x.values,q.yaw.values; D=Drive(z['U'],z['Tr'],z['win']); u=D.U; t=q.t.values
    l=np.searchsorted(u[:,0],t-.5); h=np.searchsorted(u[:,0],t,'right'); turn=(D.cum[h]-D.cum[l])/np.maximum(h-l,1)>=2
    a,b,tap,_=gen.power(r,0); s0=np.where(tap,np.nan,ratio(a,b)); c=gen.fit(*SPL[r]); Mr=calibrate(*synth(c,'raw'),ks=KS6)[0]
    print(r,'slots',len(q),'dur',round(t[-1]-t[0]),'s turn frac',turn.mean().round(2))
    L.append(dict(route=r,world='real vs C6',**st(q.s.values-M_C6.hs(x,yaw),turn,q.s.isna().mean())))
    L.append(dict(route=r,world='real vs RT(pose)',**st(q.s.values-s0,turn,q.s.isna().mean())))
    L.append(dict(route=r,world='R0 vs RTraw',**st(s0-Mr.hs(x,yaw),turn,np.isnan(s0).mean())))
    A=[];B=[]
    for i in range(20):
        o=gen.generate(r,0,i,c); Mg=calibrate(*synth(c,'gen',i))[0]; A.append(st(o.s.values-Mg.hs(x,yaw),turn,o.s.isna().mean())); B.append(st(o.s.values-s0,turn,o.s.isna().mean()))
    L.append(dict(route=r,world='4A vs RTgen',**pd.DataFrame(A).median())); L.append(dict(route=r,world='4A vs RT(pose)',**pd.DataFrame(B).median()))
print(pd.DataFrame(L).round(3).to_string(index=False))
# station calibration noise: real LOSO variance vs synthetic
for r in SPL:
    c=gen.fit(*SPL[r]); V=np.median([calibrate(*synth(c,'gen',i))[1] for i in range(10)],0); print(r,'V_s real',VS6.round(4),'synthetic',V.round(4),'ratio',(V/VS6).round(2))
