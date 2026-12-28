import numpy as np, math
from routes import *
z=np.load('map/pts.npz'); W=z['xy_m']-np.array([2.0477,.0057]); sc=z['scans']; print('scan support',np.percentile(sc,[5,25,50,75,95]))
from scipy.spatial import cKDTree
W=W[sc>=3]; print('wall pts kept',len(W))
W=W[np.abs(W[:,1])>.55]                        # floating points inside the corridor were single-scan sightings
FRONT,HALF=.388,.26
def seg(p,a,b):
    p,a,b=map(np.array,(p,a,b)); u=b-a; t=np.clip(((p-a)@u)/(u@u),0,1); return float(np.hypot(*(p-a-t*u)))
def front_margin(x,y,h,lat=0):
    c,s=math.cos(h),math.sin(h); d=W-np.array([x-lat*s,y+lat*c]); f=d@np.array([c,s]); l=np.abs(d@np.array([-s,c]))
    m=(l<HALF)&(f>0); return f[m].min()-FRONT if m.any() else 9.
def run(k,r):
    T=table(r['pts'],0. if r['pts'][0]==(0,0) else None or math.degrees(math.atan2(r['pts'][1][1]-r['pts'][0][1],r['pts'][1][0]-r['pts'][0][0])))
    print('\n==',k,r['name'],'length %.2f'%sum(t[6] for t in T))
    seen=set()
    for i,x,y,hi,t,ho,L in T:
        key=(round(x,2),round(y,2),round(hi),round(ho))
        if key in seen: continue
        seen.add(key)
        msg=''
        if abs(t)>1 or i==0 or L==0:
            d={n:math.hypot(x-a,y-b) for n,(a,b) in TURN_BAD.items()}
            sx=abs((x-.07+.3)%.6-.3); sy=abs((y+.23+.3)%.6-.3)
            msg+=f' turn {t:6.1f} S1 {d["S1"]:.2f} S2 {d["S2"]:.2f} S3 {d["S3"]:.2f} seam dx {sx:.2f} dy {sy:.2f}'+('  <<0.5m RULE' if abs(t)>1 and min(d.values())<=.5+1e-9 else '')
        if L:
            q=T[i+1][1:3]; diag=min(abs(wrap(ho-90*j)) for j in range(4))>5; h=math.radians(ho)
            hit=[f'{n}:{seg(p,(x,y),q):.2f}' for n,p in DIAG.items() if seg(p,(x,y),q)<.15] if diag else []
            s=np.arange(0,L+1e-9,.02); side=min(np.hypot(*(W-np.array([x+a*math.cos(h),y+a*math.sin(h)])).T).min() for a in s)
            fm=[min(front_margin(x+a*math.cos(h),y+a*math.sin(h),h,l) for a in s) for l in (0,-.05,.05)]
            msg+=f' | leg {L:.3f} @ {ho:6.1f} wall {side:.2f} front margin {fm[0]:.2f} (±5cm {min(fm):.2f}) {"DIAG "+",".join(hit) if diag else ""}'
        print(f'{i:2d} ({x:.2f},{y:.2f}) in {hi:6.1f}'+msg)
if __name__=="__main__":
  for k,r in list(OLD.items())+list(R.items()): run(k,r)
for k,r in R.items():
    st=steps(r['pts']); print(k,'steps',len(st),'len',round(sum(q for a,q in st if a=='line'),2),'turns',sum(a=='turn' for a,q in st),'t03 %.0f t06 %.0f'%(dur(st,.03),dur(st,.06)))
st=steps(LOOP_OLD); print('old loop .03 model from (1.3,0):',dur(st,.03)-dur(steps([(0,0),(1.3,0)]),.03),'actual 1446')
st=steps(ZIG_OLD); print('zig old model',dur(st,.03),'actual 368 (window)')
