import os,sys
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open("run_v4.py").read().split("rows=[]\nfor run")[0]; __file__=os.path.join(CODE,"run_v4.py"); exec(compile(src,"run_v4.py","exec"))
import load
for run in ['B','c2orig_rf']:
    load.ROOT='/home/user/work/stage/inputs' if run=='B' else '/home/user/work/r30_root'
    U=inputs(run); w=np.abs(U.wz.values); nz=w[w>0]
    print(run,'min nonzero deg/s %.4f'%np.rad2deg(nz.min()),'pct5 %.4f'%np.rad2deg(np.percentile(nz,5)),'dt med %.4f'%np.median(np.diff(U.t)),
          'quantum deg/s %.5f'%np.rad2deg(np.min(np.diff(np.unique(U.wz.values)))))
