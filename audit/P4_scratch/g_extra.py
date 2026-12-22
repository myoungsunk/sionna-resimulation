import io, json, numpy as np, pandas as pd
from c_lib import *
from c_lib import _z
pd.set_option('display.width',250)
POSE=pd.read_csv(P4+'/server_trace/DYNAMIC_8RUNS_POSES.csv'); P=pd.read_csv('c_traj_paths.csv.gz')
# (a) partial presence among single reflections
w=P[P.label.isin(['left','right','floor','ceiling'])]; pr=w[w.present<1]
print('single reflections with partial frequency presence:',len(pr)); print(pr.groupby(['seq','dup']).agg(n=('pos','size'),npos=('pos','nunique'),pres_min=('present','min'),pres_med=('present','median'),rho_max=('rho','max'),tau_min=('tau_ns','min')).to_string())
pairs=w[w.label.isin(['left','right'])].copy(); pairs['isdup']=pairs.groupby(['pos','seq']).dup.transform('any'); q=pairs[pairs.isdup].sort_values(['pos','seq','dup'])
k=q.groupby(['pos','seq']).agg(kept_pres=('present','first'),rem_pres=('present','last'),kept_rho=('rho','first'),rem_rho=('rho','last'))
print('dup pairs:',len(k),' kept partial & removed full:',int(((k.kept_pres<1)&(k.rem_pres==1)).sum()),' kept full & removed partial:',int(((k.kept_pres==1)&(k.rem_pres<1)).sum()),' both partial:',int(((k.kept_pres<1)&(k.rem_pres<1)).sum()))
print(k[(k.kept_pres<1)|(k.rem_pres<1)].describe().round(3).to_string())
nd=pairs[~pairs.isdup&(pairs.present<1)]; print('non-duplicated single wall reflections with partial presence:',len(nd)); print(nd.groupby('seq').agg(n=('pos','size'),pres_min=('present','min'),rho_max=('rho','max')).to_string())
# (b) plan-view occlusion test for single wall reflections
SEG={o:(QUAD[o][0][:,:2].min(0),QUAD[o][0][:,:2].max(0)) for o in NAME.values() if o not in('floor','ceiling')}
def crossings(p,q,skip):
    out=[]
    for o,(lo,hi) in SEG.items():
        if o==skip: continue
        ax=0 if hi[0]-lo[0]<1e-9 else 1; c=lo[ax]; d=q[ax]-p[ax]
        if abs(d)<1e-12: continue
        s=(c-p[ax])/d
        if not(1e-9<s<1-1e-9): continue
        v=p[1-ax]+s*(q[1-ax]-p[1-ax])
        if lo[1-ax]+1e-6<v<hi[1-ax]-1e-6: out.append(o)
        elif lo[1-ax]-1e-6<=v<=hi[1-ax]+1e-6: out.append('EDGE:'+o)
    return out
def audit(xy,anchor,seqs):
    res=[]
    for o,(mg,rp) in expected_single(xy,anchor).items():
        if o in('floor','ceiling'): continue
        cr=crossings(anchor[:2],rp[:2],o)+crossings(rp[:2],np.array(xy),o); edge=any(c.startswith('EDGE') for c in cr)
        has_single=('R'+o) in seqs; has_T=any(s.split('>').count('R'+o)==1 and all(t[0]=='T' or t=='R'+o for t in s.split('>')) and '>' in s for s in seqs)
        res.append(dict(obj=o,margin=mg,ncross=len(cr),edge=edge,has_single=has_single,has_T=has_T))
    return res
rows=[]
sq=P.groupby('pos').seq.apply(set)
for i,r in POSE.iterrows():
    for a in audit((r.x_map_m,r.y_map_m),M.V4_ANCHOR,sq[i]): rows.append(dict(pos=i,**a))
E=pd.DataFrame(rows); E['cat']=np.where(E.ncross==0,'clear',np.where(E.ncross<=2,'needs_T(<=2)','depth>3'))
print('TRAJ: expected single wall reflections by plan-view occlusion category'); print(E.groupby(['cat','has_single','has_T']).agg(n=('pos','size'),edge=('edge','sum'),margin_min=('margin','min')).to_string())
bad=E[(E.cat=='clear')&~E.has_single]; print('clear but absent:',len(bad)); print(bad.groupby('obj').agg(n=('pos','size'),margin_med=('margin','median'),margin_max=('margin','max'),edge=('edge','sum')).to_string() if len(bad) else '')
bad2=E[(E.cat=='needs_T(<=2)')&~E.has_T&~E.edge]; print('needs 1-2 transmissions, no such path in trace:',len(bad2)); print(bad2.groupby(['obj','ncross']).agg(n=('pos','size'),margin_med=('margin','median'),margin_max=('margin','max')).to_string() if len(bad2) else '')
E.to_csv('g_expected_traj.csv',index=False)
# single reflections present in trace but not expected by image-in-quad
exp=E.groupby('pos').obj.apply(set); cnt=0
for i,s in sq.items():
    for x in s:
        if x.startswith('R') and '>' not in x and x[1:] not in ('floor','ceiling','rear','curtain') and x[1:] not in exp.get(i,set()): cnt+=1
print('single wall reflections present but reflection point outside quad:',cnt)
