"""Rerun on route-start (RERUN_PLAN_ROUTE_START_20261211): shared setup.
run_ekf5f = v5common.run_ekf5 plus s_far_off: skip the s update (range kept) while the seed-median estimated |x - AXd| >= 2.0 m
(range zone 2 of zidx, the same estimate-based test the range zone filter uses). Every other setting as v5 / run_sr.py; kappa_s = 7.31
(mean of B and C2) for every run, B and C2 included (plan s2.4)."""
import os,sys
_d=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.dirname(_d)); sys.path.insert(0,_d)
import v5common as V
import load,still
from v5common import *
from model import Model,ST,AXd,zidx
src=V.src.replace('def run_ekf5(','def run_ekf5f(').replace('zupt=False,','zupt=False,s_far_off=False,')
_old="                    if not np.isfinite(zm): continue\n"
assert src.count(_old)==1
src=src.replace(_old,_old+"                    if s_far_off and zidx(np.median(St[:,0])-AXd)==2: continue\n")
exec(src,V.__dict__); run_ekf5f=V.run_ekf5f
KAP_ALL=float(np.mean([KAP['B'],KAP['C2']]))
ARMS_RS={'H0':('H0','M4','-',False),'H1':('H1','M4','-',False),'H2':('H2','M5','A',False),'H2-F':('H2','M5','A',True),'H2s pose':('H2s','M4','B',False)}
def arm_rs(name,U,X,Tr,a,b,**kw):
    arm,mk,var,far=ARMS_RS[name]; M=Model4(ST,mk,'elev')
    return run_ekf5f(U=U,X=X,Tr=Tr,model=M,arm=arm,t0=a,t1=b,rss=ZS[mk],rrr=RR['elev'],dyf=DYF,
                     variant=('B' if var=='B' else 'A'),kappa_s=(KAP_ALL if var=='A' else 1.0),zupt=True,s_far_off=far,**kw)
BC2=os.environ['BC2_ROOT']; SR=os.environ['SR_ROOT']
def use_run(run):
    """point loaders at the right data root and work dir (B, C2: R13 branch; the rest: short-route branch)"""
    r13=run in ('B','C2')
    load.ROOT=still.ROOT=(BC2 if r13 else SR); os.environ['WORK']=(os.environ['BC2_WORK'] if r13 else os.environ['SR_WORK'])
STARTS=pd.read_csv(os.path.join(os.path.dirname(_d),'short_routes','route_start_times.csv')).set_index('run')
def bases(run,X,Tr):
    """(basis, t0) list. P01 = the start used by every earlier result (data start, max(first txn, first truth) - 0.5 s)."""
    r=STARTS.loc[run]; out=[('R2',float(r.r2_mono)),('P01',max(X.t.min(),Tr.t.min())-0.5)]
    if np.isfinite(r.r1_mono): out.append(('R1',float(r.r1_mono)))
    return out
