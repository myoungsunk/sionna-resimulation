"""Record filter trajectories, prior states at transactions and per-update innovations (H0/H1/H2 M4, today's baseline). Filter unchanged."""
import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
s2=open('ekf_v2.py').read(); a=s2.index('def run_ekf2'); b=s2.index('    return per,ex,trace')+len('    return per,ex,trace')
s2=s2[a:b]
for old,new in [("        P=F@P@F.transpose(0,2,1)+Q\n","        P=F@P@F.transpose(0,2,1)+Q\n        TRJ.append(St[:,:3].copy()); TT.append(ut[k])\n"),
                ("            row=x.iloc[xi]; xi+=1\n","            row=x.iloc[xi]; xi+=1\n            PRI.append((row.t,row.txn,St[:,:4].copy(),np.diagonal(P,axis1=1,axis2=2)[:,:4].copy()))\n"),
                ("ok=ni<=GATE\n","ok=ni<=GATE\n                REC.append((row.t,row.txn,q,ni.copy(),ok.copy(),nu.copy()))\n")]:
    assert s2.count(old)==1,old; s2=s2.replace(old,new)
exec(s2.replace('def run_ekf2','def run_ekf2x'))
C=pickle.load(open('/home/user/work/r30w/rc/sweep_cal.pkl','rb'))['CURRENT']
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy(); X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
D={}
for arm in ('H0','H1','H2'):
    TRJ,TT,PRI,REC=[],[],[],[]
    per,ex,_=run_ekf2x(U,X,Tr,Model4(C['ST'],'M4','elev'),arm,t0,t1,rss=C['ZS']['M4'],rrr=RR['elev'],dyf=np.ones(3),variant='A',kappa_s=C['kappa'])
    D[arm]=dict(per=per,tt=np.array(TT),trj=np.array(TRJ,dtype=np.float32),
        pri_t=np.array([p[0] for p in PRI]),pri_txn=np.array([p[1] for p in PRI]),pri_st=np.array([p[2] for p in PRI]),pri_P=np.array([p[3] for p in PRI]),
        rec=pd.DataFrame(dict(t=[r[0] for r in REC],txn=[r[1] for r in REC],kind=[r[2] for r in REC])),rec_ni=np.array([r[3] for r in REC]),rec_ok=np.array([r[4] for r in REC]),rec_nu=np.array([r[5] for r in REC]))
    print(run,arm,per.head_rmse.median(),flush=True)
D['meta']=dict(t0=t0,t1=t1,AXd=AXd,AYd=AYd,SEEDS=list(SEEDS),Tr=Tr,X=X[['t','txn','s','range_direct_m','pair_leg']],U=U)
pickle.dump(D,open(f'/home/user/work/r30w/zeta/rec_{run}.pkl','wb'))
print('done')
