"""Scene simulation: the three drives with invalid ranges re-run, five untouched drives taken from the stored files; then the original judge."""
import glob, pandas as pd, os
S='/mnt/project-files/station_scene_sim_20261228/results/'; N='/home/user/w/v2/scene/results/'
for f in sorted(glob.glob(S+'raw_*.csv.gz')):
    b=os.path.basename(f); n=N+b
    if not os.path.exists(n) or os.path.exists(N+'only3_'+b): continue
    o=pd.read_csv(f); w=pd.read_csv(n); T=['B','c2s','Zigzag']; assert set(w.drive)==set(T); k=['scene','cond','drive','noise','set','arm']; q=o[o.drive.isin(T)]; m=q.merge(w,on=k,suffixes=('_o','')); assert len(m)==len(q)==len(w)
    print(b,'runs',len(w),'max |heading change| %.3f'%(m['head']-m.head_o).abs().max(),'drive means %.4f'%(m.groupby(['cond','set','arm'])[['head','head_o']].mean().diff(axis=1).iloc[:,1].abs().max()))
    os.rename(n,N+'only3_'+b); pd.concat([o[~o.drive.isin(T)],w]).to_csv(n,index=False)
