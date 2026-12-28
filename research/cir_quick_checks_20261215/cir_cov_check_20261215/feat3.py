import sys, os, hashlib, numpy as np, pandas as pd
sys.path.insert(0,'/home/user/work/cirq'); from rfb import probes
ROOT='/home/user/dl/r5/'
IDX=pd.read_csv(ROOT+'R5_station_sweep/INDEX.csv')
sha={}
for l in open(ROOT+'SHA256SUMS.txt'):
    h,p=l.split(None,1); sha[p.strip().lstrip('*').lstrip('./')]=h
PTS=pd.read_csv('in/station_sweep_points_recal.csv')
want=set(PTS.raw_sha256)
PAR=(-79.678,7.989,-84.693,5.927,2.697,0.05,0.05); G=np.linspace(-140,20,16001)
def fwd(x,x0,w,s): return x-(1-s)*w*np.logaddexp(0,(x-x0)/w)
def fp_recal(fu,ru):
    x0r,wr,x0f,wf,k,sr,sf=PAR; x=np.interp(ru,fwd(G,x0r,wr,sr),G); u=x-k; return fu+(u-fwd(u,x0f,wf,sf))
def feats(c,fp,noise):
    a=np.abs(c); p=a**2; i0=int(np.floor(fp))
    n2=max(np.median(p[:max(i0-40,10)]),1.0)  # noise floor from pre-fp taps
    W=slice(i0-2,i0+61); pw=np.clip(p[W]-n2,0,None); t=np.arange(i0-2,i0+61)-fp
    E=pw.sum()+1e-9
    m1=(pw*t).sum()/E; ds=np.sqrt(max((pw*(t-m1)**2).sum()/E,0))
    seg=a[i0-2:i0+61]; ku=((seg-seg.mean())**4).mean()/(seg.var()**2+1e-12)
    pk=i0-2+int(np.argmax(a[i0-2:i0+30]))
    fpa=np.interp(fp,np.arange(len(a)),a)
    e_fp=np.clip(p[i0-1:i0+4]-n2,0,None).sum()  # ~first-path pulse window
    e_late=np.clip(p[i0+4:i0+61]-n2,0,None).sum()
    e_near=np.clip(p[i0+4:i0+11]-n2,0,None).sum() # 4..10 taps after fp (~1.2-3 m excess)
    return dict(rise=pk-fp, pk2fp=a[pk]/max(fpa,1), mex=m1, drms=ds, kurt=ku, fpfrac=e_fp/E,
                late2fp=10*np.log10((e_late+1)/(e_fp+1)), near2fp=10*np.log10((e_near+1)/(e_fp+1)), snr=10*np.log10(a[pk]**2/n2), Efp=e_fp, sh0=a[i0]/a[i0+1], sh2=a[i0+2]/a[i0+1], sh3=a[i0+3]/a[i0+1], sh4=a[i0+4]/a[i0+1], fpfr=fp-i0, Elate=e_late, Enear=e_near, Etail=np.clip(p[i0+11:i0+61]-n2,0,None).sum(), drms_late=np.sqrt(max((np.clip(p[i0+4:i0+61]-n2,0,None)*(np.arange(i0+4,i0+61)-fp)**2).sum()/(e_late+1e-9),0)))
rows=[]
for _,r in IDX.iterrows():
    h=sha.get(r.path)
    if h not in want: continue
    for q in probes(ROOT+r.path):
        d=dict(sha=h,txn=q['txn'],typ=q['typ'],port='A' if q['ctrl']==1 else 'B',fp=q['fp'],rxpacc=q['rxpacc'],fp_dbm=q['fp_dbm'],rx_dbm=q['rx_dbm'],
               fp_unc=q['fp_unc'],rx_unc=q['rx_unc'],sat=q['sat'])
        d.update(feats(q['c'],q['fp'],q['noise'])); rows.append(d)
D=pd.DataFrame(rows); D[['fp_unc','rx_unc']]=D[['fp_unc','rx_unc']].astype(float); D['fp_rc']=fp_recal(D.fp_unc.values,D.rx_unc.values); D.to_pickle('probe_feats3.pkl'); print(len(D),D.sha.nunique(),'of',len(want))
