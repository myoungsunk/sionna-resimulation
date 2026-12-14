import os,sys; CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
print('DYF',DYF.round(3),'KAP',{k:round(v,3) for k,v in KAP.items()},'RHO',{k:round(v,3) for k,v in RHO.items()})
for run in ['B','C2']:
    Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t')
    out=((X.t<Tr.t.min())|(X.t>Tr.t.max())).sum(); dt=np.diff(X.t.values)
    xx,yy,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    v=np.hypot(np.gradient(xx,X.t),np.gradient(yy,X.t)); w=np.abs(np.gradient(np.unwrap(pp),X.t))
    still=(v<0.005)&(w<np.radians(1))
    bb=np.searchsorted(DYB,np.abs(yy-AYd))
    print(run,'n',len(X),'outside truth',out,'dt med %.3f p95 %.3f max %.2f'%(np.median(dt),np.percentile(dt,95),dt.max()),'still frac %.2f'%still.mean(),
      'bin n',[int((bb==i).sum()) for i in range(3)],'bin MSE',[round(np.mean(e[bb==i]**2),4) for i in range(3)],
      'rho moving-only %.3f'%np.corrcoef(e[:-1][~still[:-1]&~still[1:]],e[1:][~still[:-1]&~still[1:]])[0,1])
    zz=zidx(xx-AXd); print('   bin x zone counts',pd.crosstab(bb,zz).values.tolist())
