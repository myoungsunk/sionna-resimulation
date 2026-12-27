import os,sys; CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
exec(open('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/sub.py').read())
for kind in ['M4','M5']:
    rows=[]
    for i,r in ST.iterrows():
        Mi=Model(ST.drop(i).reset_index(drop=True),kind); g=S[S.station==r.station].sort_values('psi_deg')
        e=g.s_meas.values-Mi.hs(g.dx_m.values+AXd,np.deg2rad(g.psi_deg.values))[0]
        rows.append(dict(station=r.station,dx=r.dx,m=e.mean(),vh=np.mean((e-e.mean())**2),ms=np.mean(e**2),psi=g.psi_deg.values,dev=e-e.mean()))
    R=pd.DataFrame(rows); R['z']=zidx(R.dx)
    print(kind,'overall: B=mean m^2 %.4f (sd %.3f) | Vh %.4f | total ms %.4f'%((R.m**2).mean(),np.sqrt((R.m**2).mean()),R.vh.mean(),R.ms.mean()))
    for z in range(3): q=R[R.z==z]; print('  zone',z,'n',len(q),'B %.4f (sd %.3f)  Vh %.4f (sd %.3f)  frac B %.2f'%((q.m**2).mean(),np.sqrt((q.m**2).mean()),q.vh.mean(),np.sqrt(q.vh.mean()),(q.m**2).mean()/q.ms.mean()))
    # positions: merge duplicate pairs (average m)
    pos=positions(True); mm=[]; 
    for mem in pos: q=R[R.station.isin(mem)]; mm.append((q.dx.mean(),q.m.mean()))
    mm=np.array(sorted(mm)); d=np.diff(mm[:,0]); r1=np.corrcoef(mm[:-1,1],mm[1:,1])[0,1]
    print('  adjacent positions n',len(mm)-1,'mean spacing %.3f m rho1 %.3f -> L=%.3f m'%(d.mean(),r1,-d.mean()/np.log(r1) if r1>0 else np.nan))
    # correlogram by separation bins (raw, no mean removal) for reference
    A=[(abs(a[0]-b[0]),a[1]*b[1],a[1]**2,b[1]**2) for ii,a in enumerate(mm) for b in mm[ii+1:]]
    A=np.array(A)
    for lo,hi in [(0.2,0.4),(0.4,0.7),(0.7,1.0),(1.0,1.5),(1.5,2.5)]:
        k=(A[:,0]>=lo)&(A[:,0]<hi); print('   sep %.1f-%.1f n %d corr %.3f'%(lo,hi,k.sum(),A[k,1].sum()/np.sqrt(A[k,2].sum()*A[k,3].sum())))
    # heading autocorrelation of within-station deviation at 10deg lag
    num=den=0
    for _,r in R.iterrows():
        p,dv=r.psi,r.dev; dp=np.diff(p); k=(dp>5)&(dp<15); num+=np.sum(dv[:-1][k]*dv[1:][k]); den+=np.sqrt(np.sum(dv[:-1][k]**2)*np.sum(dv[1:][k]**2))
    rh=num/den; print('  heading-lag ~10deg corr of within-station dev %.3f -> Lpsi %.1f deg'%(rh,-10/np.log(rh) if rh>0 else np.nan))
