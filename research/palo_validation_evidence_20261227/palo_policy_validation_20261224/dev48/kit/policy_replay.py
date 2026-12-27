"""Read-only C6 offline motion policy diagnostics. No robot I/O. Python >=3.9, NumPy.
Input: one C6-style NPZ in the ORIGINAL C6 coordinate frame, one comparison folder.
Output: new directory. RF epoch results follow the pilot. The 1-second table is
a motion-update replay proxy, not end-to-end online service availability.
"""
from pathlib import Path
import argparse, hashlib, csv, json, sys
import numpy as np
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(v,msg):
    if not v: raise ValueError(msg)
def write(p,rows):
    with p.open('x',newline='',encoding='utf8') as f:
        wr=csv.DictWriter(f,fieldnames=rows[0].keys()); wr.writeheader(); wr.writerows(rows)
def check(p):
    with np.load(p,allow_pickle=False) as f:
        u,x,r,w=[np.array(f[k],dtype=float) for k in ['U','X','Tr','win']]
        if 'txn' in f: require(f['txn'].shape==(len(x),),'txn shape')
    require(w.shape==(2,) and np.isfinite(w).all() and w[1]-w[0]>=2,'win seconds')
    rows={}
    for a,k,n in [(u,'U',3),(x,'X',3),(r,'Tr',4)]:
        require(a.ndim==2 and a.shape[1]==n,k+' shape')
        require(np.isfinite(a[:,0]).all() and (np.diff(a[:,0])>0).all(),k+' times must increase')
        require(not np.isinf(a).any() and (k=='X' or np.isfinite(a).all()),k+' bad values')
        b=a[(a[:,0]>=w[0])&(a[:,0]<=w[1])]
        require(len(b)>=2,'too few '+k+' within win')
        rows[k]=dict(n=len(b),max_gap_s=float(np.diff(b[:,0]).max()),first_minus_start_s=float(b[0,0]-w[0]),end_minus_last_s=float(w[1]-b[-1,0]))
    require((np.abs(x[np.isfinite(x[:,1]),1])<=1.000001).all(),'s outside [-1,1]')
    require((np.abs(np.diff(r[:,3]))<np.pi).all(),'Tr yaw must be unwrapped rad')
    u=u[(u[:,0]>=w[0])&(u[:,0]<=w[1])]
    x=x[(x[:,0]>=w[0])&(x[:,0]<=w[1])]
    require(r[0,0]<=u[0,0]+1e-6 and r[-1,0]>=u[0,0],'reference does not cover initial pose')
    used=x[x[:,0]<=u[-1,0]]
    require(len(used)>1 and np.isfinite(used[:,1]).any(),'no valid s in window')
    require(((used[:,2]>.5)&(used[:,2]<15)).any(),'no eligible range')
    rows['meta']=dict(npz_sha256=sha(p),window=w.tolist(),n_rf_used=len(used),n_s=int(np.isfinite(used[:,1]).sum()),n_range=int(((used[:,2]>.5)&(used[:,2]<15)).sum()),gyro_zero_fraction=float(np.mean(u[:,2]==0)),gt_end_gap_s=float(max(0,w[1]-r[-1,0])),gt_start_gap_s=float(max(0,r[0,0]-w[0])))
    rows['review']=[]
    if r[0,0]>w[0] or r[-1,0]<w[1]:rows['review'].append('GT edge not covered. RF metric may clamp edge. Do not certify.')
    if rows['U']['max_gap_s']>.2 or rows['Tr']['max_gap_s']>.5:rows['review'].append('check IMU/GT gaps')
    if np.any(np.isfinite(x[:,2])&((x[:,2]<=.5)|(x[:,2]>=15))):rows['review'].append('invalid range ignored by C6')
    return u,x,r,w,rows
def source(folder):
    entries=Path(__file__).with_name('C6_SHA256SUMS').read_text().splitlines()
    for line in entries:
        h,n=line.split(); require(sha(folder/n)==h,'unverified original: '+n)
    file=folder/'code/kernel_multi.py'
    src=file.read_text()
    # Replace two lines in a hash-pinned source in memory. Only instrument s and log states.
    marker='        ntry[q] += S'
    require(src.count(marker)==1,'update marker')
    hook="""
        if q=='s':
            diag = np.abs((np.rad2deg(St[:,2])+45)%90-45)>37.5
            turn = speed[xi]>=2.
            mask = {'fixed':np.zeros(S,bool),'diag':diag,'turn':np.full(S,turn),'both':diag & turn,'turn_other':(~diag) & turn}
            drop = ctl[xi] if ctl is not None else mask[policy]
            chosen[xi]=drop
            if policy=='fixed':
                # Pre/post update in degrees at the SAME motion step. Reference never enters the policy.
                loc[xi,:,0]=2*diag+int(turn)
                loc[xi,:,1]=ok
                loc[xi,:,2]=nu
                loc[xi,:,3]=Hr[:,2]
                loc[xi,:,4]=St[:,2]
                loc[xi,:,5]=St[:,2]+np.where(ok,PH[:,2]*nu/Sn,0.)
                loc[xi,:,6]=ut[k]
            counts[0]+=1
            counts[1]+=~ok
            counts[2]+=drop
            counts[3]+=ok & drop
            ok &= ~drop
            counts[4]+=ok
"""
    src=src.replace(marker,hook+marker)
    marker='    eh = np.rad2deg(np.array(eh))'
    require(src.count(marker)==1,'state marker')
    src=src.replace(marker,'        history[k] = St[:,:3]\n'+marker)
    return compile(src,str(file),'exec'),str(file)
class Col:
    def __init__(self,a): self.a=a
    def to_numpy(self): return self.a
def longest(mask):
    z=np.flatnonzero(~np.r_[False,mask,False])
    return int((np.diff(z)-1).max())
def cells(loc,ref):
    t=loc[:,:,6]; j=np.searchsorted(ref[:,0],t)
    ok=(j>0)&(j<len(ref))&(np.diff(ref[:,0])[np.clip(j-1,0,len(ref)-2)]<=.5)
    z=np.interp(t,ref[:,0],ref[:,3])
    sq=lambda a:np.rad2deg((a-z+np.pi)%(2*np.pi)-np.pi)**2
    loss=sq(loc[:,:,5])-sq(loc[:,:,4])
    rows=[]
    for c in range(4):
        m=(loc[:,:,0]==c); b=m&ok&(loc[:,:,1]==1)
        avg=lambda a:float(np.mean(a[b])) if b.any() else ''
        rows.append(dict(D=c//2,T=c%2,attempt_per_seed=float(m.sum()/m.shape[1]),usable_per_seed=float(b.sum()/m.shape[1]),mean_nu_s=avg(loc[:,:,2]),mean_abs_Hpsi_rad_inv=avg(abs(loc[:,:,3])),mean_post_minus_pre_deg2=avg(loss),harmful_pct=avg(100*(loss>0))))
    return rows

def pairs(data,n):
    def col(name,k):
        return np.array([z[k] for z in data if z['policy']==name])
    def med(v): return float(np.median(v))
    rows=[]
    for p in ('diag','turn','both','turn_other'):
        for b in ['fixed']+(['turn','diag','turn_other'] if p=='both' else []):
            h='grid_heading_rmse_deg'; k='grid_position_p95_m'; f='grid_bad_pct'; l='grid_longest_s'
            rows.append(dict(policy=p,baseline=b,heading_gain_deg=med(col(b,h)-col(p,h)),p95_ratio=med(col(p,k)/np.maximum(col(b,k),1e-12)),failure_change_pp=med(col(p,f)-col(b,f)),longest_change_s=med(col(p,l)-col(b,l))))
    controls=[]
    for group in ['shift_both','shift_turn','inside_both']:
        p=group.split('_')[-1]
        for i in range(n):
            b=f'{group}_{i:03d}'
            require(np.array_equal(col(b,'policy_condition'),col(p,'policy_condition')),'unmatched intention')
            gap=col(b,'s_accept')-col(p,'s_accept')
            controls.append(dict(policy=p,control=b,gain_vs_control_deg=med(col(b,h)-col(p,h)),control_grid_rmse_deg=med(col(b,h)),max_accept_difference=int(max(abs(gap)))))
    return rows,controls

def replay(p,folder,out,n):
    u,x,ref,w,qa=check(p)
    src,filename=source(folder)
    a=np.genfromtxt(folder/'c6_snapshot/calibration/stations_22.csv',delimiter=',',names=True,dtype=None,encoding='utf-8')
    t=x[:,0]; l=np.searchsorted(u[:,0],t-.5); h=np.searchsorted(u[:,0],t,'right')
    total=np.r_[0.,np.cumsum(abs(np.rad2deg(u[:,2])))]
    speed=(total[h]-total[l])/np.maximum(h-l,1)
    grid=w[0]+np.arange(1,int(np.floor(w[1]-w[0]))+1)
    kk=np.searchsorted(u[:,0],grid,'right')-1
    age=grid-u[np.maximum(kk,0),0]
    stale=(kk<1)|(age>1.)
    ind=np.searchsorted(ref[:,0],grid)
    gap=np.diff(ref[:,0])[np.clip(ind-1,0,len(ref)-2)]
    gt=(grid>=ref[0,0])&(grid<=ref[-1,0])&(gap<=.5)
    true=np.stack([np.interp(grid,ref[:,0],ref[:,j]) for j in (1,2,3)],axis=1)
    require((gt&~stale).any(),'no comparable 1s samples')
    qa['meta'].update(grid_n=len(grid),grid_gt_excluded=int((~gt).sum()),grid_stale=int(stale.sum()),gyro_windows_empty=int((h==l).sum()))
    byseed=[]; med=[]; detail=[]
    require(not out.exists(),'output exists')
    require(0<=n<=500,'0..500 repeats')
    usable=np.flatnonzero((t<=u[-1,0]) & np.isfinite(x[:,1]))
    rot=usable[speed[usable]>=2.]
    plans={}; loc=np.full((len(t),20,7),np.nan)
    groups=['shift_both','shift_turn','inside_both']
    extra=[f'{g}_{i:03d}' for g in groups for i in range(n)]
    rng=np.random.default_rng(20261224)
    qa['meta'].update(shifts=n,offset_seed=20261224,finite_s=len(usable),turn_pool=len(rot))
    offsets=[]
    for key in ['H0','H1','fixed','diag','turn','both','turn_other']+extra:
        sc=dict(__file__=filename,policy=key,speed=speed)
        exec(src,sc)
        ns=len(sc['SEEDS'])
        counts=np.zeros((5,ns),int)
        hist=np.full((len(u),ns,3),np.nan)
        require(ns==20,'seed set')
        chosen=np.zeros((len(t),ns),bool)
        ctl=None
        if key in extra:
            group,target,_=key.split('_')
            pool=rot if group=='inside' else usable
            shift=int(rng.integers(1,len(pool))) if len(pool)>1 else 0
            ctl=np.zeros_like(chosen)
            ctl[pool]=np.roll(plans[target][pool],shift,axis=0)
            offsets.append(dict(control=key,pool=len(pool),shift=shift,changed_fraction=float(np.mean(ctl!=plans[target]))))
        elif key in ['both','turn']:plans[key]=chosen
        sc.update(counts=counts,history=hist,chosen=chosen,ctl=ctl,loc=loc)
        m=sc['StationModel']({k:Col(a[k]) for k in a.dtype.names})
        run=sc['run'](u,ref,*w,t,x[:,1],None if key=='H0' else x[:,2:3],[(sc['AX1'],sc['AY1'])],m,key not in ('H0','H1'))
        s=hist[np.maximum(kk,0)]
        err=s-true[:,None,:]; pos=np.linalg.norm(err[:,:,:2],axis=2)
        yaw=abs(np.rad2deg(sc['wrap'](err[:,:,2])))
        bad=(pos>.30)|(yaw>5)|stale[:,None]
        valid=gt&~stale
        sub=[]
        for j,seed in enumerate(sc['SEEDS']):
            row=dict(policy=key,seed=seed,rf_heading_rmse_deg=run['head_rmse'][j],rf_position_p95_m=run['xy_p95'][j],grid_heading_rmse_deg=np.sqrt(np.mean(yaw[valid,j]**2)),grid_position_p95_m=np.percentile(pos[valid,j],95),grid_bad_pct=100*bad[gt,j].mean(),grid_longest_s=longest(bad[:,j]&gt),s_attempt=counts[0,j],nis_reject=counts[1,j],policy_condition=counts[2,j],removed_after_nis=counts[3,j],s_accept=counts[4,j])
            sub.append(row)
        byseed+=sub
        med.append(dict(policy=key,**{k:float(np.median([z[k] for z in sub])) for k in sub[0] if k not in ('seed','policy')}))
        if key in extra:continue
        for i,g in enumerate(grid):
            detail.append(dict(policy=key,t_s=g,reference_valid=int(gt[i]),stale=int(stale[i]),age_s=age[i],heading_abs_med_deg=float(np.median(yaw[i])) if valid[i] else '',position_med_m=float(np.median(pos[i])) if valid[i] else '',n_bad=int(bad[i].sum()) if gt[i] else ''))
    main,ctrl=pairs(byseed,n)
    qa['meta']={k:(int(v) if isinstance(v,np.integer) else v) for k,v in qa['meta'].items()}
    out.mkdir(parents=True,exist_ok=False)
    write(out/'paired.csv',main)
    write(out/'fixed_cells.csv',cells(loc,ref))
    if ctrl:
        write(out/'controls.csv',ctrl)
        write(out/'offsets.csv',offsets)
    (out/'qa.json').write_text(json.dumps(qa,indent=2))
    for filename,rs in [('summary.csv',med),('by_seed.csv',byseed),('samples_1s.csv',detail)]: write(out/filename,rs)
    print('C6 offline diagnostics only:',out)
    for z in med[:7]:print(z['policy'],round(z['rf_heading_rmse_deg'],4),round(z['grid_heading_rmse_deg'],4))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('npz',type=Path)
    parser.add_argument('--source',type=Path,help='unchanged awpl_dlp_vs_anchors_20261221 directory')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--shifts',type=int,default=0,help='offline controls per group (0..500)')
    args=parser.parse_args()
    if bool(args.source)!=bool(args.out):parser.error('supply both --source and --out, or neither')
    if args.source:replay(args.npz,args.source.resolve(),args.out,args.shifts)
    else:print(json.dumps(check(args.npz)[-1],indent=2))
