import os,sys; CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
import load
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'
    os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    Tr,d=truth(run); T=Tr.dropna(subset=['x','y','yaw']).reset_index(drop=True)
    tt=np.arange(T.t.min(),T.t.max(),2.0); x=np.interp(tt,T.t,T.x); y=np.interp(tt,T.t,T.y); ya=np.interp(tt,T.t,T.yaw)
    dx,dy=np.diff(x),np.diff(y); sp=np.hypot(dx,dy)/2.0; m=sp>0.03
    md=np.degrees(np.arctan2(dy,dx)); yw=np.degrees(ya[:-1])
    dd=(yw-md+180)%360-180
    fwd=np.abs(dd)<30; rev=np.abs(dd)>150
    # travel direction of the main straight legs: motion along x?
    along=np.abs(np.cos(np.radians(md)))>0.94
    print(f"{run:13s} moving n={m.sum():4d} yaw≈motion {fwd[m].mean():.2f} yaw≈motion+180 {rev[m].mean():.2f} | motion ∥x {along[m].mean():.2f}  | first-moving yaw {yw[m][0]%360:.0f} dir {md[m][0]:.0f}")
    U=inputs(run); print("   ds<0 frac %.3f, path %.0f m, speed p90 %.3f"%((U.ds<-1e-5).mean(),np.abs(U.ds).sum(),np.percentile(sp,90)))
    if 'vx' in U: print('   odom vx<0 frac',(U.vx<-0.02).mean().round(3))
