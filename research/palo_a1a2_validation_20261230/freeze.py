import json,hashlib,platform,pandas as pd,numpy as np,scipy
import analysis as a
from pathlib import Path
s=json.loads(Path('replay_config.json').read_text())
assert len(a.x)==22 and np.all(np.diff(a.x)>0)
model=dict(model='E',revision='PALO-WCL-E-20261230',formula='s = c(u) + a(u)*cos(2*psi) + b(u)*sin(2*psi)',input='anchor-relative u=x-xA, v=y-yA [m]; heading psi [rad] in the corridor map',source='R5 only, 22 stations; A1/A2 validation, no refit',anchor_map_m=[5.3586,.0156],height_gap_m=1.568,interpolation='linear in signed u, hold endpoints; right derivative at interior knots, zero longitudinal derivative at both endpoints and outside',knots_m=a.x.tolist(),c_a_b=a.cf.tolist(),contrast='(P_A-P_B)/(P_A+P_B), A=ctrl1, B=ctrl0; static PRIMARY uses mean dBm per repeated port then linear power',replay=s,sha256=hashlib.sha256(Path('input/stations_22.csv').read_bytes()).hexdigest())
Path('final_model.json').write_text(json.dumps(model,indent=2),encoding='utf-8')
from predict import observe
from rails import corr,build
from center_check import recal
def test(ok,why):
 if not ok: raise ValueError(why)
p=pd.read_csv('frozen_predictions.csv')
r=observe(p.u,p.v,np.deg2rad(p.psi))
e=float(np.max(abs(r['s']-p.E)));test(e<1e-7,'frozen E')
test(len(p)==1175 and p.n.sum()==33408,'primary')
tr=pd.read_csv('transactions.csv.gz')
d=tr[tr.valid==1]
V=np.stack([recal(d['fp'+str(i)],d['rx'+str(i)]) for i in range(3)],axis=1)
port=d[['port0','port1','port2']].values
pa=10**(((V*port).sum(axis=1)/port.sum(axis=1))/10)
pb=10**(((V*(1-port)).sum(axis=1)/(1-port).sum(axis=1))/10)
te=np.max(np.abs((pa-pb)/(pa+pb)-d.s));test(te<1e-10,'transcripts')
rng=np.random.default_rng(20261230)
q=np.array([rng.uniform(-4,4,2000),rng.uniform(-1.,1.,2000),rng.uniform(-np.pi,np.pi,2000)])
ls=build(pd.read_csv('stations.csv'))
u,v,h=q
delta,gx,gy=corr(u,v,ls)
H=observe(*q)['H_uvpsi'];h0=1e-6;err=0.
for j in range(3):
 step=h0*np.eye(3)[j,:,None]
 g=(observe(*(q+step))['s']-observe(*(q-step))['s'])/(2*h0)
 err=max(err,float(abs(g-H[:,j]).max()))
 if j<=1:
  num=(corr(*(q+step)[:2],ls)[0]-corr(*(q-step)[:2],ls)[0])/(2*h0)
  err=max(err,float(abs(num-[gx,gy][j]).max()))
test(err<1e-7,'jacobian')
t=pd.read_csv('tracking.csv')
test(len(t)==800 and not t.duplicated(['drive','seed','arm']).any(),'replay rows')
m=t.groupby(['arm','drive']).head_deg.median().unstack().mean(axis=1)
np.testing.assert_allclose(m.loc[['B','D','Dprime','E','rails']],[8.022207,4.819745,3.141984,2.939571,2.89720],atol=1e-5)
z=pd.read_csv('audit.csv')
test(len(z)==34 and z.outer.all() and z.matched.sum()==66537 and z.different.sum()==z.missing.sum()==0,'archive')
evidence=dict(station_E_max_abs_error=e,all_valid_transaction_max_abs_error=te,random_jacobian_tests=2000,max_abs_jacobian_error=err,mean_heading_deg=m.to_dict(),python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__)
Path('self_check.json').write_text(json.dumps(evidence,indent=2))
print(evidence)
