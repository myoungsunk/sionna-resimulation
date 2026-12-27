"""Plan routes in C6 drive frame. No ROS or hardware I/O. --toy is a plumbing test only."""
from pathlib import Path
import argparse,math
import numpy as np
from policy_replay import source,Col,write,require
DT=.05
AX=3.3109063368029705
DX,DY=2.0476936631970295,.00571432716697462
FAMS=('A','D','P0F','P45F','P0S','P45S','S','Z')
BASE={'dev':11000,'test':71000}
def spec(split,i):
    g=np.random.default_rng(BASE[split]+i)
    side=1 if (i//3)%2==0 else -1
    hand=1 if (i//6)%2==0 else -1
    if split=='dev':hand=1 if i%2==0 else -1
    rho=[.32,1.24,2.24][i%3]+g.uniform(-.14,.14)
    return side,hand,rho,g.uniform(.024,.032),g.uniform(-.055,.055),g.uniform(5.5,6.1),g.uniform(.16,.23)
def build(split,i,f):
    side,hand,rho,v,y,fast,a=spec(split,i)
    x=AX+side*rho; face=-side
    yaw=0 if face==1 else 180
    if f in ('A','Z'): x=AX+side*(1.73+rho*.22)
    if f in ('Z','D'): y-=hand*a; yaw+=face*hand*45
    moves=[]
    def pause(sec):moves.append(np.zeros((round(sec/DT),2)))
    def step(dist=0,turn=0,w=6):
        t=max(abs(dist)/v,abs(turn)/w)
        # Constant-speed core with 0.5 s ramps at both ends, exact final displacement.
        m=10; n=max(2*m+1,math.ceil(t/DT)+m)
        r=np.arange(n)+.5; p=np.minimum(np.minimum(r,n-r)/m,1.)
        moves.append(np.outer(p/p.sum(),[dist,np.deg2rad(turn)]))
    pause(3.)
    if f=='A':step(3.55)
    elif f=='D':step(2*a*np.sqrt(2.))
    elif f.startswith('P'):
        w=fast if f.endswith('F') else 1.5
        diag=f.startswith('P45')
        for direction in [hand,-hand]:
            for j,angle in enumerate([45,45,-45,-45]):
                step(turn=angle*direction,w=w)
                pause(.5)
                if j==(0 if diag else 1):pause(12.)
            pause(3.)
    elif f=='S':
        # Four continuous arcs with slowing at changes of curvature.
        R=.255
        for angle in [60,-60,-60,60]:step(R*np.pi/3,angle*face*hand,w=fast)
    elif f=='Z':
        for j in range(6):
            step(2*a*np.sqrt(2.))
            if j<5:step(turn=-90*(-1)**j*face*hand,w=fast)
    else:raise ValueError(f)
    pause(3.)
    ds,dp=np.concatenate([np.zeros((1,2))]+moves).T
    t=np.arange(len(ds))/20
    psi=np.deg2rad(yaw)+np.cumsum(dp)
    x=x+np.cumsum(ds*np.cos(psi-dp/2)); y=y+np.cumsum(ds*np.sin(psi-dp/2))
    require(abs(y).max()<=.40 and x.min()>=.8 and x.max()<=5.8,'corridor bounds')
    # Inertial channel uses trapezoidal C6 convention. Smooth input without perfect trajectory copying.
    wz=(dp+np.r_[dp[1:],0])/(2*DT)
    tr=np.c_[t,x,y,psi]
    return tr,ds,wz
def motion(ds,wz,t,seed):
    g=np.random.default_rng(seed)
    drift=g.normal(0,.03)+np.cumsum(g.normal(0,.0003*np.sqrt(DT),len(t)))
    w=wz*(1+g.normal(0,.003))+np.deg2rad(drift+g.normal(0,.08/np.sqrt(DT),len(t)))
    return np.c_[t,ds*(1+g.normal(0,.003)+g.normal(0,.01,len(ds))),w]
def model(folder):
    src,fn=source(folder.resolve()); sc=dict(__file__=fn);exec(src,sc)
    a=np.genfromtxt(folder/'c6_snapshot/calibration/stations_22.csv',delimiter=',',names=True,dtype=None,encoding='utf-8')
    return sc,sc['StationModel']({k:Col(a[k]) for k in a.dtype.names})
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--split',choices=BASE,default='dev')
    p.add_argument('--block',type=int,nargs='+')
    p.add_argument('--family',nargs='+',choices=FAMS,default=FAMS)
    p.add_argument('--toy',type=Path,metavar='C6_FOLDER')
    p.add_argument('--rep',type=int,default=0,help='motion realization index 0..19')
    a=p.parse_args(); require(0<=a.rep<20,'rep')
    if a.toy:
        require(a.split=='dev','test arm is not for toy observations')
        sc,m=model(a.toy)
    blocks=6 if a.split=='dev' else 24
    a.out.mkdir(exist_ok=False,parents=True)
    rows=[]
    for i in a.block if a.block is not None else range(blocks):
        require(0<=i<blocks,'block index')
        for f in a.family:
            tag=f'{a.split}{i:02d}_{f}'
            out=a.out/tag;out.mkdir()
            tr,ds,wz=build(a.split,i,f); t=tr[:,0]
            seed=(BASE[a.split]+i)*100+a.rep
            u=motion(ds,wz,t,seed)
            k=np.arange(6,len(t),6);txn=np.arange(1,len(k)+1)
            X=np.full((len(k),3),np.nan);X[:,0]=t[k]
            data=dict(U=u,Tr=tr,win=t[[0,-1]],txn=txn,X=X)
            np.savez_compressed(out/'input.npz',**data)
            poses=[dict(run=tag,txn=int(n),t_mono_s=t[j],x_map_m=tr[j,1]+DX,y_map_m=tr[j,2]+DY,z_m=.232,yaw_deg=np.rad2deg(tr[j,3]),trace_file=f'position_{l:05d}.npz') for l,(j,n) in enumerate(zip(k,txn))]
            write(out/'poses.csv',poses)
            # This toy is same-model, uncalibrated noise. No dependence on D or T.
            if a.toy:
                g=np.random.default_rng(seed+9000000)
                x,y,psi=tr[k,1:].T
                X[:,1]=np.clip(m.hs(x,psi)[0]+g.normal(0,.04,len(k)),-1,1)
                r=sc['hr_anchor'](x,y,sc['AX1'],sc['AY1'])[0]+g.normal(0,.06,len(k))
                X[txn%2==0,2]=r[txn%2==0]
                np.savez_compressed(out/'toy.npz',**data)
            D=abs((np.rad2deg(tr[k,3])+45)%90-45)>37.5
            T=abs(np.rad2deg(wz[k]))>=2.
            rows.append(dict(split=a.split,block=i,family=f,run=tag,rep=a.rep,motion_seed=seed,seconds=t[-1],distance_m=ds.sum(),xmin=tr[:,1].min(),xmax=tr[:,1].max(),max_abs_y=abs(tr[:,2]).max(),n_slots=len(k),**{f'ideal_D{d}T{q}':int(((D==d)&(T==q)).sum()) for d in [0,1] for q in [0,1]}))
    write(a.out/'routes.csv',rows)
    print(len(rows),'templates,',sum(z['n_slots'] for z in rows),'slots,',sum(z['seconds'] for z in rows),'s')
if __name__=='__main__':main()
