import json, hashlib, numpy as np, pandas as pd
from pathlib import Path
ROOT=Path('.'); z=np.load('P2/runs/grid_l3.npz'); r=z['r_m']; deg=z['phi_deg']; a=z['s_psi']; sx=z['s_x']; sy=z['s_y']; st=z['s_tapmean']
print('axes', r[:3], r[-1], deg[:3], a.shape)
S0=.09
# --- independent area weighting: exact annulus areas, and Cartesian uniform sampling ---
edges=np.r_[0,(r[1:]+r[:-1])/2,5.0]; ring=(edges[1:]**2-edges[:-1]**2)/2           # area per unit dphi
W=np.broadcast_to(ring[:,None,None],a.shape).copy()
Rr,F=np.meshgrid(r,np.radians(deg),indexing='ij'); X=5.3564+Rr*np.cos(F); Y=Rr*np.sin(F)
cor2=(abs(Y)<=.6)&(X>=2)&(X<=9.3); COR=np.broadcast_to(cor2[:,:,None],a.shape)
print('corridor cells',int(COR.sum()),'area by weights [m^2]',(ring[:,None]*cor2).sum()*np.radians(5),'true 8.76')
with np.errstate(divide='ignore'): sig=lambda sp=0: np.degrees(np.sqrt(S0**2+sp**2*(sx**2+sy**2))/abs(a))
def wmed(v,w,q=.5):
    o=np.argsort(v,kind='stable'); c=np.cumsum(w[o]); return v[o][np.searchsorted(c,q*c[-1])]
s0=sig()
print('area median fixed heading 0..315:',[round(float(wmed(s0[...,k][cor2],W[...,k][cor2])),1) for k in range(0,72,9)])
cellw=np.ones_like(W); cellw[0,1:]=0
print('cell median (r=0 once):        ',[round(float(wmed(s0[...,k][cor2],cellw[...,k][cor2])),1) for k in range(0,72,9)])
print('cell median (plain, old audit):',[round(float(np.median(s0[...,k][cor2])),1) for k in range(0,72,9)])
for sp in (0,.05,.1,.2,.5):
    q=sig(sp); print('sp',sp,'corridor area <3,<5,<10:',[round(float((W*COR*(q<t)).sum()/(W*COR).sum()),4) for t in (3,5,10)],' cells(r0 once):',[round(float((cellw*COR*(q<t)).sum()/(cellw*COR).sum()),4) for t in (3,5,10)],' plain cells:',[round(float((q<t)[COR].mean()),4) for t in (3,5,10)],
      ' grid area:',[round(float((W*(q<t)).sum()/W.sum()),4) for t in (3,5,10)])
print('share r<=.6 in corridor: area',(W*COR*(Rr[:,:,None]<=.6+1e-9)).sum()/(W*COR).sum(),'cells(r0 once)',(cellw*COR*(Rr[:,:,None]<=.6+1e-9)).sum()/(cellw*COR).sum(),'plain',(Rr[:,:,None]<=.6+1e-9)[COR[:,:,:1].repeat(1,2)].mean() if False else (cor2&(Rr<=.6+1e-9)).sum()/cor2.sum())
# Cartesian uniform Monte Carlo over the corridor rectangle, nearest polar cell
g=np.random.default_rng(1); n=400000; x=g.uniform(2,9.3,n)-5.3564; y=g.uniform(-.6,.6,n); rr=np.hypot(x,y); ok=rr<=5.0
ir=np.clip(np.rint(rr/.1).astype(int),0,50); jp=np.rint(np.degrees(np.arctan2(y,x))%360/5).astype(int)%72
print('Cartesian MC, median fixed heading:',[round(float(np.median(s0[ir,jp,k])),1) for k in range(0,72,9)])
for sp in (0,.1,.5):
    q=sig(sp)[ir,jp,:]; print('Cartesian MC sp',sp,'<3,<5,<10',[round(float((q<t).mean()),4) for t in (3,5,10)])
# --- distance: heading-mean information ---
I=a**2/S0**2; print('raw heading-mean I r=0,1,2,3,5',np.round(I.mean((1,2))[[0,10,20,30,50]],2))
print('raw median sigma r=0,5',np.round([np.median(s0[i]) for i in (0,50)],2))
d5=(np.roll(st,-1,2)-np.roll(st,1,2))/(2*np.radians(5)); print('tapmean 5deg diff I r=0..5',np.round((d5**2/S0**2).mean((1,2))[[0,10,20,30,40,50]],2))
c=np.fft.fft(st,axis=2)/72; k=np.fft.fftfreq(72,1/72)
pars=(k**2*abs(c)**2).sum(2)/S0**2; k2=k.copy(); k2[36]=0; pars0=(k2**2*abs(c)**2).sum(2)/S0**2
print('tapmean exact (Parseval, Nyquist dropped) r=0..5',np.round(pars0.mean(1)[[0,10,20,30,40,50]],2)); print('   Nyquist kept',np.round(pars.mean(1)[[0,10,20,30,40,50]],2))
# zero-padded trig interpolation to 0.25 deg then fine central difference
cp=np.zeros(st.shape[:2]+(1440,),complex); cc=np.fft.fft(st,axis=2); cp[...,:36]=cc[...,:36]; cp[...,-35:]=cc[...,-35:]; fine=np.fft.ifft(cp,axis=2).real*20
df=(np.roll(fine,-1,2)-np.roll(fine,1,2))/(2*np.radians(.25)); print('tapmean interp 0.25deg diff r=0..5',np.round((df**2/S0**2).mean((1,2))[[0,10,20,30,40,50]],2))
print('harmonic power share above k=8 in tapmean (aliasing risk):',float((abs(c[...,9:36])**2).sum()/(abs(c[...,1:36])**2).sum()))
bt=pars0; print('tap-mean phi max/min r=1,2,3,5',np.round((bt.max(1)/bt.min(1))[[10,20,30,50]],2)); bi=I.mean(2); print('raw phi max/min',np.round((bi.max(1)/bi.min(1))[[10,20,30,50]],3))
# --- drives ---
for run in ('B','C2'):
    t=pd.read_csv(f'P2/runs/drives_{run}.csv'); print(run,len(t),{c:[round(float((t[c]<x).mean()),3) for x in (3,5,10)]+[round(float((t[c]>10).mean()),3),round(float(t[c].median()),2)] for c in ('sigma_eq_deg','sigma_eq_mapicp_deg','sigma_eq_opposite_deg')})
    print('  sigma_eq vs s_psi col maxdiff', float(abs(np.degrees(S0/t.s_psi.abs().clip(1e-9))-t.sigma_eq_deg).clip(upper=1e3).max()))
cj=json.load(open('P2/runs/compute.json',encoding='utf-8')); print([ (k,v) for k,v in cj['values'].items() if 'poses' in k]); print({k:v for k,v in cj.items() if k!='values'})
# --- hashes ---
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
aj=json.load(open('P2/runs/analyze.json',encoding='utf-8')); top=ROOT.resolve().parents[1]
loc={'forward_replay_inputs/poses.csv':top/'deliverables/AWPL_3ZONE_GITHUB_20261210/payload/forward_replay_inputs/poses.csv','LP_plus45_bank.npz':top/'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/LP_plus45_bank.npz','LP_minus45_bank.npz':top/'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/LP_minus45_bank.npz','meas_ffd_forward.py':top/'meas_ffd_forward.py'}
for sec in ('inputs','outputs','scripts'):
    for k,h in aj[sec].items():
        p=loc.get(k,ROOT/k); print('analyze',sec,k,'OK' if p.exists() and sha(p)==h else 'MISMATCH/MISSING')
