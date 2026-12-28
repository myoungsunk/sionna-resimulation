import sys; sys.path.insert(0,'/home/user/w/rx/research/awpl_rxlevel_recal_mw_20261213'); import os; os.environ['OPENBLAS_NUM_THREADS']='1'
from recal import *; from pathlib import Path; import pandas as pd; from multiprocessing import Pool
x0r,wr,_,_,_,sr,_=PARAMETERS['PRIMARY']
def f(d):
    ev={}
    for p in sorted(Path('/home/user/w/raw',d).glob('*.rfb5')):
        for e in rfb5_results(p.read_bytes()): ev[e['txn']]=e
    o=[]
    for t,e in ev.items():
        v={}
        for port in 'AB':
            q=[r for r in e.get('rx',[]) if r['type'][:1]==port and r.get('received') and r.get('fp_dbm') is not None]
            if not q or any(r.get('rx_dbm_uncorrected') is None for r in q): break
            fp=np.array([r['fp_dbm_uncorrected'] for r in q],float); rx=np.array([r['rx_dbm_uncorrected'] for r in q],float)
            m=lambda z: np.mean(10**(z/10)); v[port]=(m(fp_recal(fp,rx)),m(np.interp(rx,fwd(INPUT_GRID,x0r,wr,sr),INPUT_GRID)))
        if len(v)==2: s=lambda i:(v['A'][i]-v['B'][i])/(v['A'][i]+v['B'][i]); o.append((t,e.get('ok') is True,s(0),s(1)))
    r=pd.DataFrame(o,columns=['txn','ok','s_fp','s_tot']); r.to_csv(f'/home/user/w/tp/{d}.csv',index=False); return d,len(ev),len(r)
if __name__=='__main__':
    with Pool(4) as p: print(p.map(f,['Loop','B','b_seam055','c2a','c2s','Zigzag','c2orig','c2t'],chunksize=1))
