"""Prespecified diagnostic. Use 20 circular shifts on replicate r00 for each P0F, P45F, S."""
from report import read,boot,require,write
from pathlib import Path
import numpy as np
import argparse,json
def block_gain(folder):
    data=read(folder/'controls.csv')
    offsets=read(folder/'offsets.csv')
    rows=[a for a in data if a['control'].startswith('inside_both_')]
    require([a['control'] for a in rows]==[f'inside_both_{i:03d}' for i in range(20)],'need --shifts 20')
    require(all(int(a['max_accept_difference'])==0 for a in rows),'accepted count mismatch: review')
    changed=[float(a['changed_fraction']) for a in offsets if a['control'].startswith('inside_both_')]
    require(len(changed)==20 and min(changed)>0,'degenerate control: review')
    return np.median([float(a['gain_vs_control_deg']) for a in rows])
def run(p,out,split):
    seen=set();v=[]
    for i in range(24 if split=='test' else 6):
        gain=[]
        for f in ('P0F','P45F','S'):
            folder=p/f'{split}{i:02d}_{f}'/'r00'
            qa=json.loads((folder/'qa.json').read_text());m=qa['meta']
            require(not qa['review'] and not any(m[k] for k in ('grid_gt_excluded','grid_stale','gyro_windows_empty')),str(folder)+' review required')
            require(m['npz_sha256'] not in seen,'duplicate input');seen.add(m['npz_sha256'])
            gain.append(block_gain(folder))
        v.append(gain+[np.mean(gain)])
    result=[]
    for col,a in zip(['P0F','P45F','S','fast_and_curve'],np.asarray(v).T):
        mean,lo,hi=boot(a,split);result.append(dict(group=col,control_minus_both_deg=mean,lo95=lo,hi95=hi,block_n=len(a)))
    write(out,result)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--split',choices=['test','dev'],required=True);a=p.parse_args();run(a.folder,a.output,a.split)
