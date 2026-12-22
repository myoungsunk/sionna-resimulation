import io, json, numpy as np, pandas as pd
from c_lib import *
from c_lib import _z
np.set_printoptions(linewidth=220,precision=4,suppress=True)
g='02_simulation/results/'; bk=bank(); PSI=np.arange(0,360,5.0); A=M.RT_ANCHOR
print('task x y fmt | obj: n_paths, tau(ns), |J|_F at mid node per path, |sum J|_F, rho each, rho coherent sum, ang diff deg, present frac')
for r in json.loads(_z.read(g+'RUN_MANIFEST.json'))['receipts']:
    raw=np.load(io.BytesIO(_z.read(g+r['path']))); fmt='bin' if 'bin_path_offsets' in raw.files else 'adp'
    t=load(io.BytesIO(_z.read(g+r['path']))); rows,i0=describe(t,(r['x_m'],r['y_m']),A)
    h=synth(bk,t,PSI); pd_=(abs(h[i0])**2).sum()
    line=[]
    for r_ in rows:
        if r_['label'] in ('left','right') :
            pass
    seqs={}
    for r_ in rows:
        if r_['label'] in ('left','right'): seqs.setdefault(r_['seq'],[]).append(r_['i'])
    for s,ii in seqs.items():
        mid=len(t['node_freq_hz'])//2
        jn=[np.linalg.norm(t['jones'][mid,i]) for i in ii]; js=np.linalg.norm(sum(t['jones'][mid,i]*np.exp(-2j*np.pi*t['node_freq_hz'][mid]*(t['tau'][i]-t['tau'][ii[0]])) for i in ii))
        rho=[np.sqrt((abs(h[i])**2).sum()/pd_) for i in ii]; rs=np.sqrt((abs(h[ii].sum(0))**2).sum()/pd_)
        ad=np.rad2deg(np.ptp(t['ang'][:,ii],axis=1)).max() if len(ii)>1 else 0
        line.append(f"{s}: n={len(ii)} tau={rows[ii[0]]['tau_ns']:.3f} |J|={np.round(np.array(jn)*1e3,3)} |sumJ|={js*1e3:.3f} rho={np.round(rho,3)} rho_sum={rs:.3f} dAng={ad:.3f} pres={[round(rows[i]['present'],2) for i in ii]} diag={rows[ii[0]]['diag_dist_m']:.2f} rp=({rows[ii[0]]['rp_x']:.2f},{rows[ii[0]]['rp_z']:.2f})")
    print(r['task'],r['x_m'],r['y_m'],fmt,'|',' || '.join(line))
