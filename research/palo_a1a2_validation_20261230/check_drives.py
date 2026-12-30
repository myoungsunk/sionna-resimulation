"""Run from this folder with the unpacked palo_wcl_theory_20261229 path."""
import sys,inspect,json
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from shared import check_input, SEEDS, c, sc, conf, np, pd, parallel,splitlog,KNOT,AX,AY,VK,GATE
from direction import run as direction_replay
import analysis as an
from rails import build,corr
lanes=build(pd.read_csv('stations.csv'))
np.testing.assert_allclose(KNOT,an.x,atol=1e-10,rtol=0)
np.testing.assert_allclose(conf('E')['c']['prof'][:3].T,an.cf,atol=1e-12,rtol=0)
def ext(u,v):return corr(u,v,lanes)
def edit(s):
 a='; v = q[:3]'; b='upd({0: np.where(inr, g[0]+g[1]*C+g[2]*D, 0.), 2:'
 assert s.count(a)==s.count(b)==1
 return s.replace(a,'; dc,gx,gy=ext(dx,dy); v=q[:3]+dc').replace(b,'upd({0: np.where(inr, g[0]+g[1]*C+g[2]*D, 0.)+gx[0]+gx[1]*C+gx[2]*D, 1: gy[0]+gy[1]*C+gy[2]*D, 2:')
def extra():
 code=inspect.getsource(sc.kernel).replace("s = p.read_text();","s = edit(p.read_text());").replace("{'__name__': 'kern1s'}","{'__name__':'kern1s','ext':ext}")
 ctx={**vars(sc),'edit':edit,'ext':ext}
 exec(compile(code,'rail_2d','exec'),ctx)
 return ctx['kernel']()
def run(n):
 U,X,T,ids,t,k,u,v,p=splitlog(n)
 y=X[ids,1];result=[];rf=[]
 md=an.models(u,v);md['rails']=md['E']+ext(u,v)[0].T
 for name,co in md.items():
  err=y-an.out(np.rad2deg(p),co)
  rf.append([n,name,len(y),an.rms(err),sum(np.abs(v)>.35)])
 initial=None
 for key in ['B','D','E','rails']:
  z=extra()(U,X,T,[conf('E')]) if key=='rails' else sc.RUN(U,X,T,[conf(key)])
  if initial is not None:np.testing.assert_array_equal(initial,z['hist'][0,:,0,:])
  else:initial=z['hist'][0,:,0,:]
  score,counts=sc.grid_score(U,T,z['hist'],U[0,0],U[-1,0])
  assert counts['stale']==0 and counts['no_reference']==0
  for i,s in enumerate(SEEDS):
   result.append([n,s,key,score['head'][0,i],score['xy'][0,i]])
 for name,s,_,heading,xy in direction_replay(n):
  result.append([name,s,'Dprime',heading,xy])
 print(n,'finished',flush=True)
 return result,rf
if __name__=='__main__':
 o=conf('E')['c']
 def val(x):return np.asarray(x).tolist()
 info={key:val(o[key]) for key in ['b0','b1','lo','hi','ks','kr','vs','vr']}
 info.update(anchor_drive=[AX,AY],variance_knots_m=val(VK),seed=val(SEEDS),gate=val(GATE))
 Path('replay_config.json').write_text(json.dumps(info,indent=2))
 w=parallel(run)
 for j,col,nam in [(0,'drive seed arm head_deg xy_cm','tracking'),(1,'drive arm n rmse beyond_035','drive_contrast')]:
  z=pd.DataFrame([e for part in w for e in part[j]],columns=col.split())
  if j==0:assert len(z)==800
  an.save(z,nam)
  if j==0:
   d=z.groupby(['drive','arm'])[['head_deg','xy_cm']].median().reset_index()
   print(d.pivot(index='drive',columns='arm',values='head_deg').round(4))
   an.save(d,'track_medians')
   print(d.groupby('arm')[['head_deg','xy_cm']].mean())
  else:
   print(np.sqrt(z.groupby('arm').rmse.apply(lambda s:np.mean(s**2))))
