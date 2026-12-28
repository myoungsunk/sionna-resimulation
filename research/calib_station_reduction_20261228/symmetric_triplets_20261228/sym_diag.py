from other_drives import *
T=[(11-k,11,11+k) for k in range(1,11)]
def q(a):
    n,st=a; kern._IN[n]=load(n,st); D=Data(); c22=calibrate(range(22),D); C=[calibrate(s,D) for s in T]
    cf=[kern.cfg(c) for c in C]+[kern.cfg(c,rng=c22) for c in C]+[kern.cfg(c,rng=c22,var=c22) for c in C]+[kern.cfg(c22,rng=c) for c in C]
    o=kern.run(n,cf); return [dict(drive=n,arm=v,d=k+1,head=np.median(o['head'][i*10+k])) for i,v in enumerate(('full','S+range22','S+R22','s22+range')) for k in range(10)]
if __name__=='__main__':
    with Pool(4) as p: d=pd.DataFrame(sum(p.map(q,JOBS[:8],chunksize=1),[]))
    print(d.groupby(['d','arm'])['head'].mean().unstack().round(2))
    D=Data()
    for s in T:
        c=calibrate(s,D); print(s,'b1 %.3f kr %.2f ks %.1f'%(c['b1'],c['kr'],c['ks']),np.sqrt(c['vr']).round(3),np.sqrt(c['vs']).round(3),'static %.3f'%heldout(c,s,D), 'psi0,eta',[(round(float(np.rad2deg(.5*np.arctan2(m[2],m[1])))),round(float(np.hypot(m[1],m[2])),2),round(float(m[0]),2)) for m in c['mC']])
