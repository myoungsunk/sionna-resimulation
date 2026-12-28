"""Applies the rules in why3.py to its result files."""
import pandas as pd, numpy as np, warnings; warnings.simplefilter('ignore')
O='/mnt/project-files/why_three_20261228/results/'; pd.set_option('display.width',250,'display.max_columns',40); h=pd.read_csv(O+'heading_arms.csv',keep_default_na=False); h['head']=h['head'].astype(float); q=pd.read_csv(O+'drive_s_error.csv'); z=pd.read_csv(O+'zone_share.csv')
print(z.round(3).to_string())
D=['Loop','B','b_seam055','c2a','c2s','Zigzag','c2orig','c2t']
print('\n1 in-drive s RMSE, median over triplets'); s=q[(q.start=='data')&q.cls.isin(['I','E','22','drives'])].groupby(['drive','cls'])[['all','zin','zmid','zout','b0','b1','b2','b3','b4','bias_zin','bias_zout']].median(); 
for c in ('all','zin','zmid','zout','b0','b1','b2','b3','b4'): print(c, s[c].unstack().loc[D,['I','E','22','drives']].round(3).T.assign(mean=lambda t:t.mean(axis=1).round(3)).to_string(header=c=='all'))
I,E=s.xs('I',level=1).loc[D],s.xs('E',level=1).loc[D]; do,di=I.zout-E.zout,I.zin-E.zin; ok=(do>.05)&(do>2*di.abs()); print('excess out',do.round(3).to_dict(),'\nexcess in',di.round(3).to_dict(),'\nPASS' if ok.sum()>=6 else '\nFAIL',ok.sum())
def tab(st,n,m='head'): g=h[(h.start==st)&h.noise.isin([n,'-'])]; g=g.assign(v=g[m].astype(float)); return g.groupby(['arm','drive'])['v'].median().unstack()
def rec(st,n,m='head',verbose=True):
    T=tab(st,n,m); d=[x for x in D if x in T]; T=T[d]; gap=T.loc['I']-T.loc['E']; j=gap.index[gap>(1 if m=='head' else 3)]; r=(T.loc['I']-T)/gap; mr=(T.loc['I',j]-T[j]).mean(axis=1)/gap[j].mean()
    if verbose: print('\n',st,n,m,'judged',list(j)); print(T.assign(mean=T.mean(axis=1)).round(2).to_string())
    return T,r[j],mr,j
for st in ('data','box'):
    for n in ('N22','NI','NE'):
        T,r,mr,j=rec(st,n,verbose=(n=='N22')); k=[a for a in T.index if a[:2] in('I+','E+')]; v=pd.DataFrame(dict(mean_rec=mr[k],share_ge_half=(r.loc[k]>=.5).mean(axis=1))); 
        v.loc[[a for a in k if a[0]=='E'],['mean_rec']]=(T.loc['E+outI',j]-T.loc['E',j]).mean()/(T.loc['I',j]-T.loc['E',j]).mean(); v.loc['E+outI','share_ge_half']=(((T.loc['E+outI',j]-T.loc['E',j])/(T.loc['I',j]-T.loc['E',j]))>=.5).mean(); print(st,n,len(j),'judged'); print(v.round(2).T.to_string())
        if n=='N22': print('per drive recovery\n',r.loc[['I+out','I+in','I+mid','I+midout','I+outD']].round(2).to_string())
T,_,mr,j=rec('data','N22','xy',False); print('\nposition cm\n',T.loc[['I','E','22','I+out','I+in','I+outD','E+outI']].assign(mean=lambda t:t.mean(axis=1)).round(1).to_string())
print('\n3b'); a={(c,n):tab('data',n).loc[c] for c in 'IE' for n in('NI','NE')}; tot=(a['I','NI']-a['E','NE']); co=((a['I','NI']-a['E','NI'])+(a['I','NE']-a['E','NE']))/2; print(pd.DataFrame({**{f'{c},{n}':v for (c,n),v in a.items()},'coef':co,'noise':tot-co}).loc[D].round(2).T.assign(mean=lambda t:t.mean(axis=1).round(2)).to_string()); print('coef share of means',(co.mean()/tot.mean()).round(2))
print('\n4'); f=pd.read_csv('/mnt/project-files/sparse_calibration_20261224/results/other_drives_all.csv'); f=f[f.set.isin(['ends3','other3'])]; R=[]
for st in('data','box'):
    for d in [x for x in D if len(q[(q.start==st)&(q.drive==x)])]:
        A=q[(q.start==st)&(q.drive==d)&(q.set=='A3')].set_index('tri'); F=f[(f.start==st)&(f.drive==d)].set_index('stations')['head']; X=h[(h.start==st)&(h.drive==d)&(h.arm=='all110')].set_index('tri')['head']; A=A.join(F.rename('full')).join(X.rename('fix')); assert len(A)==110 and A[['full','fix']].notna().all().all(); n=A[A.cls!='E']; c=lambda t,u,v:t[[u,v]].corr('spearman').iloc[0,1]
        R.append((st,d,c(A,'all','full'),c(A,'all','fix'),c(n,'all','full'),c(A,'zout','full'),c(A,'zin','full'),c(A,'zout','fix')))
R=pd.DataFrame(R,columns=['start','drive','all_full','all_fixed','nonend_full','zout_full','zin_full','zout_fixed']); print(R.round(2).to_string()); k=R[R.start=='data'].all_full; print('PASS' if (k>=.6).sum()>=6 else 'FAIL',(k>=.6).sum())
