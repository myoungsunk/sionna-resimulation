"""L3 for Zigzag (C2): reference sensitivity using the unchanged mapicp.py/truth.py pipeline with one change per variant.
usage: python -I c2var.py VARIANT   (base | laserx087 | laseryaw | nocurtain | dropend | hold)"""
import os, sys, pickle, numpy as np
V = sys.argv[1]; W = f'/home/user/work/c2var/{V}'; os.makedirs(W, exist_ok=True)
os.environ['BC2_ROOT'] = '/home/user/work/c2root'; os.environ['WORK'] = W
sys.path.insert(0, '/home/user/work/c2var')
import load
if V == 'laserx087': load.LASER_X = -0.087
src = open('/home/user/work/c2var/mapicp.py').read()
if V == 'laseryaw':
    src = src.replace("th=amin+ainc*np.arange(len(r))", "th=amin+ainc*np.arange(len(r))+0.0314")
if V == 'nocurtain':
    src = src.replace("M=np.load(MAPD+'/reference_map_points.npz')['xy_m']", "M=np.load(MAPD+'/reference_map_points.npz')['xy_m']; M=M[M[:,0]<=11.5]")
if V == 'dropend':
    src = src.replace("M=np.load(MAPD+'/reference_map_points.npz')['xy_m']", "M=np.load(MAPD+'/reference_map_points.npz')['xy_m']; M=M[M[:,0]>0.3]")
if V == 'hold':
    src = src.replace("c,s=np.cos(prev[2]),np.sin(prev[2]); seed=prev+np.array([c*db[0]-s*db[1],s*db[0]+c*db[1],dd[2]])", "seed=prev.copy()")
    assert 'seed=prev.copy()' in src
if V == 'laserx087': src = src.replace("from load import *", "from load import *\nLASER_X=-0.087")
src = src.replace("if __name__=='__main__':", "if False:")
mod = {'__name__': 'mapicp_v'}; exec(compile(src, 'mapicp_v', 'exec'), mod)
sp = '/home/user/work/c2var/scans_C2.pkl'
if not os.path.exists(sp): pickle.dump(load.scans('C2'), open(sp, 'wb'))
import shutil; shutil.copy(sp, f'{W}/scans_C2.pkl')
D = mod['run']('C2')
sys.modules['mapicp'] = None
from truth import truth
T, d = truth('C2'); T.to_csv(f'{W}/truth_C2.csv', index=False); print(V, 'delta deg', float(np.rad2deg(d)), len(T), 'nan', int(D.mx.isna().sum()))
