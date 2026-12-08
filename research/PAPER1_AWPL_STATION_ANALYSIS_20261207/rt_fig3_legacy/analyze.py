import json,sys,numpy as np
D=sys.argv[1]
LE=0.3
def hann(n): return 0.5-0.5*np.cos(2*np.pi*np.arange(n)/(n-1))
def obs(H,tx=0):
    h=H[...,tx]; n=h.shape[1]; pad=np.zeros((h.shape[0],4*n,2),complex); pad[:,:n,:]=h*hann(n)[None,:,None]
    cir=np.fft.ifft(pad,axis=1)*n; mag=np.abs(cir); rx=mag.max(axis=1).argmax(axis=1)
    st=np.take_along_axis(mag,rx[:,None,None],axis=2)[:,:,0]; pk=st.max(axis=1); idx=(st>=LE*pk[:,None]).argmax(axis=1)
    p=np.abs(cir[np.arange(len(cir)),idx,:])**2; return (p[:,0]-p[:,1])/p.sum(axis=1), p
poses=json.load(open(D+'/inputs/rf_poses.json')); x=np.array([p['x'] for p in poses]); yaw=np.array([p['yaw_body_deg'] for p in poses])
out={}
for name in ('H_LoS','H_full'):
    H=np.load('/tmp/lfs/%s.npy'%name)
    for tx in (0,1):
        s,p=obs(H,tx); out[(name,tx)]=(s,p)
xs=np.unique(x); AX,AZ,TZ=10.0,2.65,0.45
def fit(psi_deg,s):
    A=np.c_[np.ones_like(psi_deg),np.cos(2*np.radians(psi_deg)),np.sin(2*np.radians(psi_deg))]; c,*_=np.linalg.lstsq(A,s,rcond=None)
    res=s-A@c; return c[0],np.hypot(c[1],c[2]),0.5*np.degrees(np.arctan2(c[2],c[1])),res.std()
for tx in (0,1):
    print('tx',tx)
    for xi in xs[::3].tolist()+[9.75,10.2]:
        m=np.isclose(x,xi); th=np.degrees(np.arctan2(abs(xi-AX),AZ-TZ))
        r=[fit(yaw[m],out[(n,tx)][0][m]) for n in ('H_LoS','H_full')]
        print('x=%5.2f th=%5.1f | LoS s0=%+.3f eta=%.3f psi0=%+6.1f rms=%.3f | full s0=%+.3f eta=%.3f psi0=%+6.1f rms=%.3f'%(xi,th,*r[0],*r[1]))
m=np.isclose(x,10.2); o=np.argsort(yaw[m])
for n in ('H_LoS','H_full'):
    s,p=out[(n,0)]; print(n,'x=10.2 s:',np.round(s[m][o],2).tolist())
np.savez('/home/claude/fig3/obs.npz',x=x,yaw=yaw,**{f'{n}_tx{t}_s':out[(n,t)][0] for n in ('H_LoS','H_full') for t in (0,1)},**{f'{n}_tx{t}_p':out[(n,t)][1] for n in ('H_LoS','H_full') for t in (0,1)})
