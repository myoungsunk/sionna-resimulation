"""Compare all common centerline positions across the F6 fine grids and P1."""
import csv
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent
def arrays(name,c):
    with np.load(root/name/(c+'_'+name+'.npz')) as z:
        return {key:z[key] for key in ('H_full','H_los','dx_m','dy_m','psi_deg','fp_index')}
with (root/'GRID_OVERLAP.csv').open('w',newline='') as out:
    w=csv.writer(out)
    w.writerow(['config','other_set','dx_m','headings','max_abs_full','max_abs_los','fp_index_mismatches'])
    for c in ['A','B','C']:
        a=arrays('P1',c)
        for name,offsets in [('P2a',[-.3,0,.3]),('P2b',[1.2,1.5,1.8])]:
            b=arrays(name,c)
            for x in offsets:
                i,j=[abs(z['dx_m']-x)<1e-12 for z in (a,b)]
                assert i.sum()==j.sum()==36
                for key in ['psi_deg','dy_m']:
                    np.testing.assert_array_equal(a[key][i],b[key][j])
                diffs=[np.max(abs(a[k][i]-b[k][j])) for k in ['H_full','H_los']]
                count=np.count_nonzero(a['fp_index'][i]!=b['fp_index'][j])
                w.writerow([c,name,x,i.sum(),*diffs,count])
                print(c,name,x,*diffs,count)
