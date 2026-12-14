import os,sys
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
rows=[]
for run in ['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']:
    r13=run in('B','C2'); load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
    Tr,_=truth(run); X=txn(run); X=X[X.ok==True]
    Sx=pd.read_csv(f'/home/user/work/r30w/rc/s_{run.replace("_rf","")}.csv')
    m=X[['txn','t']].merge(Sx[Sx.common],on='txn'); m=m[(m.t>=Tr.t.min())&(m.t<=Tr.t.max())]
    m['dx']=np.interp(m.t,Tr.t,Tr.x)-AXd; m['z']=zidx(m.dx)
    m['dP']=m.s_PRIMARY-m.s_CURRENT; m['dS']=m.s_SENS-m.s_CURRENT
    for z,g in m.groupby('z'):
        rows.append(dict(run=run,zone=['near','mid','far'][z],n=len(g),A_gt88=(g.lvA>-88).mean(),B_gt88=(g.lvB>-88).mean(),
            lvA=g.lvA.median(),lvB=g.lvB.median(),ds_P=g.dP.mean(),ds_S=g.dS.mean()))
R=pd.DataFrame(rows); R.to_csv('/home/user/work/r30w/rc/portchk.csv',index=False); print(R.round(3).to_string())
