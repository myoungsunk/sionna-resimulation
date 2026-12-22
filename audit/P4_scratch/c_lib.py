# Auditor's own path synthesis from traces. Uses only the frozen references (meas_ffd_forward antenna field, pattern_apply.interp_jones); no P4/p3lib code.
import sys, io, json, zipfile
import numpy as np
REPO='D:/SLAM_bot'; RES=REPO+'/research/pol_heading_causal_20261221'; P4=RES+'/P4'
sys.path[:0]=[REPO,RES+'/P3/code/ref']
import meas_ffd_forward as M
from pattern_apply import interp_jones
from b_le import my_s
F=M.FREQUENCIES_HZ; C0=299792458.0
ZIP=REPO+'/deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip'
_z=zipfile.ZipFile(ZIP); SC=json.loads(_z.read('02_simulation/scene_f6/SCENE.json'))
NAME={i+1:b['object'] for i,b in enumerate(SC['material_bindings'])}
QUAD={}  # object -> list of quads (4x3 arrays)
for o in NAME.values():
    txt=_z.read(f'02_simulation/scene_f6/{o}.ply').decode().replace('\r','')
    hd,body=txt.split('end_header\n'); nv=int([l for l in hd.split('\n') if l.startswith('element vertex')][0].split()[-1])
    v=np.array([list(map(float,l.split())) for l in body.split('\n')[:nv]]); QUAD[o]=[v[i:i+4] for i in range(0,nv,4)]
def plane(o):
    v=np.vstack(QUAD[o]); ax=int(np.ptp(v,axis=0).argmin()); assert np.ptp(v[:,ax])<1e-9; return ax,float(v[0,ax])
def bank(): return M._DirectBank([REPO+f'/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/{p}_bank.npz' for p in M.PORTS],'npz_257')
def dirv(th,ph): return np.stack((np.sin(th)*np.cos(ph),np.sin(th)*np.sin(ph),np.cos(th)),-1)
def synth(bk,t,yaws_deg):
    """(path, yaw, freq, rx) for TX0."""
    n=len(t['tau']); J=interp_jones(t['jones'],t['node_freq_hz'],F,t['present'])  # (f,n,3,3)
    tx=bk._field(dirv(t['ang'][0],t['ang'][1]),np.broadcast_to(M.TX_ROTATION,(n,3,3)),bk.angular[0])  # (n,f,3)
    e=np.einsum('fnij,nfj->nfi',J,tx)*np.exp(-2j*np.pi*t['tau'][:,None]*F[None,:])[...,None]*M.FIELD_SCALE2
    d=dirv(t['ang'][2],t['ang'][3]); out=np.empty((n,len(yaws_deg),len(F),2),complex)
    for k,y in enumerate(np.deg2rad(yaws_deg)):
        R=np.array([[np.cos(y),-np.sin(y),0],[np.sin(y),np.cos(y),0],[0,0,1.0]]); Rn=np.broadcast_to(R,(n,3,3))
        for q in range(2): out[:,k,:,q]=np.einsum('nfi,nfi->nf',bk._field(d,Rn,bk.angular[q]),e)
    return out
def describe(t,tagxy,anchor):
    """Per-path label, seq, tau diff, dup flag, mirror error (single reflections), reflection-point distance to quad diagonal."""
    ev,ob=t['interactions'],t['objects']; n=len(t['tau']); k=(ev!=0).sum(1); i0=int(np.flatnonzero(k==0)[0]); assert (k==0).sum()==1
    tau=(t['tau']-t['tau'][i0])*1e9; rows=[]
    tag=np.array([tagxy[0],tagxy[1],0.232])
    for i in range(n):
        names=[NAME[int(o)] for e,o in zip(ev[i],ob[i]) if e]; kinds=[int(e) for e in ev[i] if e]
        seq='>'.join(('R' if e==1 else 'T' if e==4 else '?')+nm for e,nm in zip(kinds,names))
        if k[i]==0: lab='direct'
        elif 4 in kinds: lab='transmitted'
        elif k[i]==1: lab=names[0].split('_')[0]
        else: lab=f'multi{k[i]}'
        r=dict(i=i,label=lab,seq=seq,tau_ns=tau[i],present=float(t['present'][:,i].mean()),mirror_err_ps=np.nan,diag_dist_m=np.nan,rp_x=np.nan,rp_y=np.nan,rp_z=np.nan)
        if k[i]==1 and kinds==[1]:
            ax,c=plane(names[0]); im=tag.copy(); im[ax]=2*c-tag[ax]
            r['mirror_err_ps']=abs((np.linalg.norm(im-anchor)-np.linalg.norm(tag-anchor))/C0*1e9-tau[i])*1e3
            s=(c-anchor[ax])/(im[ax]-anchor[ax]); rp=anchor+s*(im-anchor); r['rp_x'],r['rp_y'],r['rp_z']=rp
            dmin=np.inf
            for q in QUAD[names[0]]:
                a,b=q[0],q[2]; u=(b-a)/np.linalg.norm(b-a); w=rp-a; dmin=min(dmin,np.linalg.norm(w-(w@u)*u))
            r['diag_dist_m']=dmin
        rows.append(r)
    dup=np.zeros(n,bool); near=np.zeros(n,bool); anyseq=np.zeros(n,bool)
    for a in range(n):
        for b in range(a):
            dt=abs(tau[a]-tau[b]); same=rows[a]['seq']==rows[b]['seq']; common=(t['present'][:,a]&t['present'][:,b]).any()
            if same and dt<1e-3 and common: dup[a]=True
            if same and 1e-3<=dt<5e-2: near[a]=True
            if (not same) and dt<1e-3: anyseq[a]=True
    for r_,d,nn,aa in zip(rows,dup,near,anyseq): r_['dup']=bool(d); r_['near_same_seq']=bool(nn); r_['coincident_other_seq']=bool(aa)
    return rows,i0
def expected_single(tagxy,anchor):
    """Objects whose single-reflection point (image method) falls inside the object's quad(s); occlusion NOT checked."""
    tag=np.array([tagxy[0],tagxy[1],0.232]); out={}
    for o in NAME.values():
        ax,c=plane(o); im=tag.copy(); im[ax]=2*c-tag[ax]
        if (anchor[ax]-c)*(tag[ax]-c)<=0: continue
        s=(c-anchor[ax])/(im[ax]-anchor[ax]); rp=anchor+s*(im-anchor); oth=[j for j in range(3) if j!=ax]; marg=-np.inf
        for q in QUAD[o]:
            lo,hi=q[:,oth].min(0),q[:,oth].max(0); marg=max(marg,min((rp[oth]-lo).min(),(hi-rp[oth]).min()))
        if marg>0: out[o]=(float(marg),rp)
    return out
def groups_s(h,rows,i0):
    lab=np.array([r['label'] for r in rows]); dup=np.array([r['dup'] for r in rows]); tau=np.array([r['tau_ns'] for r in rows])
    d=np.zeros(len(lab),bool); d[i0]=True; wall=np.isin(lab,['left','right'])&~dup; floor=lab=='floor'; nod=~dup
    G=dict(direct=d,full=np.ones(len(lab),bool),nodup=nod,floor=d|floor,wall=d|wall,ceiling=d|(lab=='ceiling'),end=d|np.isin(lab,['rear','curtain']),
           transmitted=d|((lab=='transmitted')&nod),multi=d|(np.char.startswith(lab,'multi')&nod),early2=d|(tau<2.0),late4=d|(tau>=4.0),
           loo_floor=nod&~floor,loo_wall=nod&~wall,loo_floor_wall=nod&~floor&~wall,loo_transmitted=nod&~(lab=='transmitted'),loo_multi=nod&~np.char.startswith(lab,'multi'))
    return {g:my_s(h[m].sum(0)) for g,m in G.items()}
def load(src):
    a=dict(np.load(src))
    if 'bin_path_offsets' not in a: return a
    off=a['bin_path_offsets']; nb=len(off)-1; keys={}; rows=[]; spread=0.0
    for k in range(nb):
        idx=np.arange(off[k],off[k+1]); base=[(tuple(int(x) for x in a['interactions'][p]),tuple(int(x) for x in a['objects'][p])) for p in idx]
        seen={}
        for p,b in sorted(zip(idx,base),key=lambda pb:(pb[1],a['tau'][pb[0]])):
            rnk=seen.get(b,0); seen[b]=rnk+1; key=b+(rnk,)
            if key not in keys: keys[key]=[len(keys),p]
            rows.append((k,keys[key][0],p)); spread=max(spread,abs(a['tau'][p]-a['tau'][keys[key][1]]))
    n=len(keys); r=np.array(rows); J=np.zeros((nb,n,3,3),complex); pres=np.zeros((nb,n),bool); J[r[:,0],r[:,1]]=a['jones'][r[:,2]]; pres[r[:,0],r[:,1]]=True
    first=np.array([v[1] for v in sorted(keys.values())])
    return dict(tau=a['tau'][first],ang=a['ang'][first].T,jones=J,node_freq_hz=a['node_freq_hz'],present=pres,interactions=a['interactions'][first].astype(np.int64),objects=a['objects'][first],tau_spread_s=spread)
