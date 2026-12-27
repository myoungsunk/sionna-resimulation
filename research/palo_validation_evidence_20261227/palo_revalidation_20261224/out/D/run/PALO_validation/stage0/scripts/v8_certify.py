"""certify_area.py: independent bound, exact + Monte Carlo coverage, fuzz against an independent evaluator, adversarial inputs."""
import sys, json, math, warnings
from fractions import Fraction
from lib import *
sys.path.insert(0,str(KIT)); from certify_area import evaluate
from scipy.optimize import brentq
SEED=20261222; rng=np.random.default_rng(SEED)
def sf(k,n,p): # P(X>=k), log-sum, no scipy.stats
    if k<=0: return 1.
    if p<=0: return 0.
    if p>=1: return 1.
    f=lambda j: math.exp(math.lgamma(n+1)-math.lgamma(j+1)-math.lgamma(n-j+1)+j*math.log(p)+(n-j)*math.log1p(-p))
    lo=math.fsum(f(j) for j in range(k)); hi=math.fsum(f(j) for j in range(k,n+1)); return hi if hi<.5 else 1-lo
def cp(k,n,a): return 0. if k==0 else brentq(lambda p:sf(k,n,p)-a,1e-300,1-1e-16,xtol=1e-15,rtol=1e-14,maxiter=500)
def kit_lower(k,n,alpha,K=1):
    """drive the kit through evaluate(): K-1 extra headings are roster-absent strata"""
    dom=pd.DataFrame(dict(cell='c',heading=[str(i) for i in range(K)],area_m2=1.)); lay=pd.DataFrame(dict(layout=['L'],n_installed=[1],k_active=[1]))
    ro=pd.DataFrame(dict(layout='L',cell='c',heading='0',block=np.arange(n).astype(str),expected_samples=1)); ou=ro.drop(columns='expected_samples').assign(actual_samples=1,all_valid=1,max_position_m=np.where(np.arange(n)<k,0.,9.),max_heading_deg=0.,max_age_s=0.)
    g,_,_=evaluate(dom,lay,ro,ou,CFG|{'alpha':alpha}); return g[g.heading=='0'].lower.iloc[0]
CFG=dict(alpha=.05,p_required=.95,max_position_m=.3,max_heading_deg=5.,max_age_s=.5,max_task_m=None)
worst=0; N=0
for n in (1,2,5,20,59,120,300):
    for k in sorted({0,1,n//2,n-2,n-1,n}&set(range(n+1))):
        for a,K in ((.05,1),(.05,6),(.01,40)): worst=max(worst,abs(kit_lower(k,n,a,K)-cp(k,n,a/K))); N+=1
print(f'bound: {N} cases, max |kit-independent| = {worst:.3e}'); assert worst<1e-10
for n in (1,10,59,120): assert abs(cp(n,n,.05)-.05**(1/n))<1e-12
print('0.05^(1/58),(1/59)',.05**(1/58),.05**(1/59)); assert .05**(1/58)<.95<=.05**(1/59)
for K in (1,2,6,40,200):
    for p in (.9,.95,.99):
        n=math.ceil(math.log(.05/K)/math.log(p)); assert (.05/K)**(1/n)>=p>(.05/K)**(1/(n-1)); 
        if p==.95: print('K',K,'min visits/stratum',n)
print('kit at exactly n=59, k=n certified:',kit_lower(59,59,.05)>=.95,' n=58:',kit_lower(58,58,.05)>=.95)
# exact coverage
mn=1
for n in (20,59,120):
    L=np.array([cp(k,n,.05) for k in range(n+1)])
    for p in np.r_[np.linspace(.02,.999,60),L[1:]-1e-9,L[1:]+1e-9]:
        if not 0<p<1: continue
        pm=np.array([math.exp(math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n-k+1)+k*math.log(p)+(n-k)*math.log1p(-p)) for k in range(n+1)]); mn=min(mn,pm[L<=p].sum())
print('exact single-item coverage, minimum over p grid incl. discontinuities',mn); assert mn>=.95-1e-9
R=200000
for n,p in ((59,.95),(59,.9491),(120,.97),(120,.95),(300,.95)):
    L=np.array([cp(k,n,.05) for k in range(n+1)]); c=(L[rng.binomial(n,p,R)]<=p).mean(); print(f'MC single n={n} p={p} coverage {c:.4f} +- {1.96*math.sqrt(c*(1-c)/R):.4f}')
# family-wise through independent table: 6 strata all truly at p just below .95 -> any false certification
for K,n in ((6,94),(6,150),(40,131)):
    L=np.array([cp(k,n,.05/K) for k in range(n+1)]); f=(L[rng.binomial(n,.95-1e-6,(R,K))]>=.95).any(1).mean(); f2=(L[rng.binomial(n,.95-1e-6,R)]>=.95).mean(); print(f'MC family K={K} n={n}: P(any false cert) independent {f:.4f}, fully dependent strata {f2:.4f} (<=0.05)')
f=0.
# end to end MC through evaluate()
cnt=0
dom=pd.DataFrame(dict(cell=['a','a','b'],heading=['0','90','0'],area_m2=[1.,1.,2.])); lay=pd.DataFrame(dict(layout=['L1','L2'],n_installed=[1,2],k_active=[1,1]))
ro=lay[['layout']].merge(dom[['cell','heading']],how='cross').merge(pd.DataFrame(dict(block=np.arange(110).astype(str))),how='cross').assign(expected_samples=3)
for _ in range(1500):
    ou=ro.drop(columns='expected_samples').assign(actual_samples=3,all_valid=1,max_position_m=np.where(rng.random(len(ro))<.9499,.1,1.),max_heading_deg=1.,max_age_s=.1); g,_,_=evaluate(dom,lay,ro,ou,CFG); cnt+=g.certified.any()
print('MC through evaluate(): false family certification rate',cnt/1500,'(1500 trials)')
# fuzz vs own evaluator
def mine(dom,lay,ro,ou,cfg):
    o={tuple(r[k] for k in ('layout','cell','heading','block')):r for r in ou.to_dict('records')}; K=len(lay)*len(dom); res={}
    for l in lay.layout:
        tot=ok=0.
        for c in dom.cell.unique():
            q=dom[dom.cell==c]; good=True
            for h in q.heading:
                r=ro[(ro.layout==l)&(ro.cell==c)&(ro.heading==h)]; s=0
                for b,e in zip(r.block,r.expected_samples):
                    z=o.get((l,c,h,b))
                    if z is None: continue
                    v=[z['max_position_m'],z['max_heading_deg'],z['max_age_s']]; s+= z['actual_samples']==e and z['all_valid']==1 and all(math.isfinite(x) and 0<=x<=m for x,m in zip(v,(cfg['max_position_m'],cfg['max_heading_deg'],cfg['max_age_s'])))
                good&= len(r)>0 and cp(s,len(r),cfg['alpha']/K)>=cfg['p_required']
            A_=q.area_m2.iloc[0]; tot+=A_; ok+=A_*good
        res[l]=ok/tot
    return res
bad=0
for T in range(120):
    nc=rng.integers(1,4); dom=pd.DataFrame([(f'c{i}',str(h),float(a)) for i,a in enumerate(rng.uniform(.5,3,nc)) for h in range(rng.integers(1,3))],columns=['cell','heading','area_m2']); lay=pd.DataFrame(dict(layout=['A','B'],n_installed=[3,2],k_active=[1,1]))
    use=dom[rng.random(len(dom))<.93]; use=dom if use.empty else use
    ro=lay[['layout']].merge(use[['cell','heading']],how='cross').merge(pd.DataFrame(dict(block=[str(i) for i in range(rng.integers(40,120))])),how='cross').assign(expected_samples=5); n=len(ro); P=rng.choice([0,.005,.03])
    ou=ro.drop(columns='expected_samples').assign(actual_samples=np.where(rng.random(n)<P/3,4,5),all_valid=np.where(rng.random(n)<P/3,0,1),max_position_m=np.where(rng.random(n)<P/3,np.nan,.29),max_heading_deg=np.where(rng.random(n)<P/3,5.01,5.),max_age_s=np.where(rng.random(n)<P/3,-1.,.5)); ou=ou[rng.random(n)>=P/3]
    cfg=CFG|{'p_required':float(rng.choice([.8,.9,.95]))}; _,_,s=evaluate(dom,lay,ro,ou,cfg); m=mine(dom,lay,ro,ou,cfg); bad+=any(abs(c-m[l])>1e-12 for l,c in zip(s.layout,s.coverage_lower))
print('fuzz 120 random trials, disagreements with independent evaluator:',bad)
# adversarial
dom=pd.DataFrame([['a','0',1.],['a','90',1.],['b','0',3.]],columns=['cell','heading','area_m2']); lay=pd.DataFrame(dict(layout=['L1','L2'],n_installed=[1,4],k_active=[1,2])); ro=lay[['layout']].merge(dom[['cell','heading']],how='cross').merge(pd.DataFrame(dict(block=[str(i) for i in range(120)])),how='cross').assign(expected_samples=5); ou=ro.drop(columns='expected_samples').assign(actual_samples=5,all_valid=1,max_position_m=.1,max_heading_deg=1.,max_age_s=.1)
rows=[]
def t(name,expect,d=dom,l=lay,r=ro,o=ou,c=None):
    try: _,_,s=evaluate(d.copy(),l.copy(),r.copy(),o.copy(),CFG|(c or {})); got='coverage='+','.join(f'{x:.3f}' for x in s.coverage_lower)
    except Exception as e: got=f'{type(e).__name__}: {str(e)[:60]}'
    rows.append(dict(case=name,expect=expect,got=got))
def mod(df,**kw):
    df=df.copy()
    for k,(i,v) in kw.items(): df[k]=df[k].astype(object); df.loc[i,k]=v
    return df
t('clean','1,1'); t('NaN metric one visit','strata a/0 L1 fails or tolerates 1 fail',o=mod(ou,max_position_m=(slice(0,20),np.nan))); t('all metrics NaN','0',o=ou.assign(max_position_m=np.nan)); t('inf metric','0',o=ou.assign(max_age_s=np.inf)); t('negative metric','0',o=ou.assign(max_heading_deg=-1)); t('text metric','0',o=ou.assign(max_age_s='bad'))
t('duplicate outcome key','error',o=pd.concat([ou,ou.iloc[:1]])); t('duplicate roster key','error',r=pd.concat([ro,ro.iloc[:1]])); t('NaN key','error',o=mod(ou,cell=(0,np.nan))); t('unpaired roster','error',r=ro.iloc[1:]); t('outcome not in roster','error',o=mod(ou,block=(0,'999')))
t('short samples','0',o=ou.assign(actual_samples=4)); t('extra samples','0',o=ou.assign(actual_samples=6)); t('no outcomes','0',o=ou.iloc[:0]); r2=ro[ro.cell!='b']; t('unvisited cell b','0.25',r=r2,o=ou[ou.cell!='b']); t('unvisited heading a/90','0.75',r=ro[ro.heading!='90'],o=ou[ou.heading!='90']); t('n=30 only','0',r=ro[ro.block.astype(int)<30],o=ou[ou.block.astype(int)<30]); t('k=0','0',o=ou.assign(all_valid=0))
t('all_valid=True bool','1',o=ou.assign(all_valid=True)); t("all_valid='1' str",'0/err',o=ou.assign(all_valid='1')); t('threshold NaN','0/err',c=dict(max_position_m=float('nan'))); t('alpha NaN','error',c=dict(alpha=float('nan'))); t('p_required=1','0',c=dict(p_required=1.)); t('area mismatch in cell','error',d=mod(dom,area_m2=(0,2.))); t('area NaN','error',d=mod(dom,area_m2=(2,np.nan))); t('k_active>N','error',l=mod(lay,k_active=(0,9)))
print('--- potential silent passes'); 
t('SILENT? max_position_m=Infinity in json','error',o=ou.assign(max_position_m=99.),c=dict(max_position_m=float('inf')))
t('SILENT? task limit key misspelled (max_task)','error or fail',o=ou.assign(max_task_m=99.),c=dict(max_task=.3)|{'max_task_m':None})
t('SILENT? same visit relabelled 1/01','error',r=(q:=pd.concat([ro[ro.block.astype(int)<60],ro[ro.block.astype(int)<60].assign(block=lambda z:'0'+z.block)])),o=q.drop(columns='expected_samples').assign(actual_samples=5,all_valid=1,max_position_m=.1,max_heading_deg=1.,max_age_s=.1))
f=ou.copy(); f.loc[(f.layout=='L1')&(f.cell=='b'),'max_position_m']=9.; t('failing cell b','L1 .25',o=f); t('SILENT? failing cell b deleted from domain+roster+outcomes','undetectable',d=dom[dom.cell!='b'],r=ro[ro.cell!='b'],o=f[f.cell!='b'])
t('SILENT? expected_samples cut to 1 and actual 1','undetectable',r=ro.assign(expected_samples=1),o=ou.assign(actual_samples=1))
g=ro[ro.block.astype(int)<94]; h=ou[ou.block.astype(int)<94]; t('K=6, n=94 all pass (needs 94)','1,1',r=g,o=h); g=ro[ro.block.astype(int)<80]; h=ou[ou.block.astype(int)<80]; t('K=6, n=80','0,0',r=g,o=h); t('SILENT? same n=80 but drop layout L2 afterwards (K=3)','undetectable',l=lay[:1],r=g[g.layout=='L1'],o=h[h.layout=='L1'])
x=lay.assign(worst_lcb=[.1,.2]); t('layouts.csv carries extra column worst_lcb','1,1',l=x)
z=pd.DataFrame(rows); z.to_csv(OUT/'v8_adversarial.csv',index=False); print(z.to_string())
