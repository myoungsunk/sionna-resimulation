"""Verify the Ideal files from disk without importing the solver. Run with Python -B."""
from pathlib import Path
import csv, hashlib, json, subprocess, sys
import numpy as np
root=Path(__file__).resolve().parent
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    return h.hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def inventory(base):
    for row in (base/'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
        h,name=row.split('  ',1)
        assert digest(base/name)==h,name
for name in ['P1','P2a','P2b','P3','Office','P1_1GHz']:
    d=root/name
    inventory(d)
    info=load(d/'run_info.json')
    for key,folder in [('source_sha256',root),('scene_sha256',root if name=='Office' else root.parent),('sha256',d)]:
        for k,sha in info[key].items():
            assert digest(folder/k)==sha,k
    assert info['scope']==(['A','B','C','B_co'] if name=='P1' else ['A','B','C'])
    subprocess.run([sys.executable,'-B',str(root/'check_grid.py'),name,*info['scope']],check=True)
with (root/'GRID_OVERLAP.csv').open() as file:
    data=list(csv.DictReader(file))
    assert len(data)==18 and all(int(a['headings'])==36 and float(a['max_abs_full'])==float(a['max_abs_los'])==int(a['fp_index_mismatches'])==0 for a in data)
for c in ('A','B','C'):
    with np.load(root/'P1'/(c+'_P1.npz')) as n,np.load(root/'P1_1GHz'/(c+'_P1_1GHz.npz')) as w:
        for k in ('pose_id','psi_deg','dx_m','dy_m','element_x_m','element_y_m'):
            np.testing.assert_allclose(n[k],w[k],atol=2e-15,rtol=0)
        for k in ('H_full','H_los'):
            print(c,k,'6.5 GHz maximum absolute difference across bands:',np.max(abs(n[k][:,128]-w[k][:,256])))
print('Ideal release verified')
