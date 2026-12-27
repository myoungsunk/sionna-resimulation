import csv,numpy as np,pandas as pd
B=set()
def F(d): return d.replace('',np.nan).to_numpy(float)
def D(a,b): a,b=F(a),F(b); assert (np.isnan(a)==np.isnan(b)).all(); return np.nanmax(np.abs(a-b))
S=['mode','kappa_src','model','run','design','range_arm','method']; T=[l.split()[1:] for l in open('tasks_ext_b.txt') if l.strip()]
R=pd.read_csv('replay.csv',low_memory=False,keep_default_na=False); bad=[]; mx=mr=0; same=0
for r,d in T:
    n=f'ext_{r}_{d}.csv'; b=open('raw/'+n,'rb').read(); L=list(csv.reader(b.decode().splitlines())); q=pd.read_csv('raw/'+n,keep_default_na=False); w=pd.read_csv('recheck/'+n,keep_default_na=False)
    N=[c for c in q if c not in S]; g=[list(x) for _,x in q.groupby(['mode','method']).seed]
    if not(len(q)==60 and b.endswith(b'\n') and {len(x) for x in L}=={27} and len(g)==3 and all(x==list(range(10,30)) for x in g) and set(q.run)=={r} and set(q.design)=={d}): bad.append(n)
    B|={(c,m) for m,x in q.groupby('method') for c in N if np.isnan(F(x[[c]])).any()}
    assert list(q)==list(w) and q[S].equals(w[S]); mx=max(mx,D(q[N],w[N])); same+=b==open('recheck/'+n,'rb').read()
    p=R[(R.run==r)&(R.design==d)&R['mode'].isin(q['mode'].unique())]; k=['mode','method','seed']; C=[c for c in N if c in p]
    p=p.astype({'seed':int}).sort_values(k); assert len(p)==60,(n,len(p)); mr=max(mr,D(p[C],q.sort_values(k)[C]))
print('checked',len(T),'bad',bad,'rerun max|diff|',mx,'byte-identical',same,'replay.csv vs raw max|diff|',mr,'cols',len(C),'blank cells in',B)
