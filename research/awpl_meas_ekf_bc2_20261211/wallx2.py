import os
import sys; from load import *
import pickle
W=pickle.load(open(os.path.join(os.environ.get('WORK','.'),'wallx.pkl'),'rb'))
def table(run):
    R,Wf,Wb=W[run]; rows=[]
    for r in R:
        xf=Wf-r['lxoff']-np.median(r['far']) if len(r['far'])>=2 else np.nan
        xb=Wb-r['lxoff']-np.median(r['back']) if len(r['back'])>=2 else np.nan
        sf=np.std(r['far']) if len(r['far'])>=2 else np.nan; sb=np.std(r['back']) if len(r['back'])>=2 else np.nan
        rows.append(dict(t=r['t'],fx=r['fx'],fy=r['fy'],fyaw=r['fyaw'],hxx=r['hxx'],xf=xf,xb=xb,nf=len(r['far']),nb=len(r['back']),sf=sf,sb=sb))
    D=pd.DataFrame(rows)
    O=rfodom(run); O=O.drop_duplicates('t').sort_values('t')
    for c in ['cx','cy','cyaw','rx','ry','ryaw']: D[c]=np.interp(D.t,O.t,O[c])
    return D
if __name__=='__main__':
    for run in ['B','C2']:
        D=table(run); D.to_pickle(os.path.join(os.environ.get('WORK','.'),f'wallx_{run}.pkl'))
        D['xw']=np.where(np.isfinite(D.xb)&(np.isnan(D.xf)|(D.fx<4.0)),D.xb,D.xf)
        D['xw']=np.nanmean(np.c_[D.xf,D.xb],1)
        bins=pd.cut(D.fx,[-1,1,2,3,4,4.5,5,5.5,6.5])
        g=D.groupby(bins,observed=True).apply(lambda g: pd.Series(dict(n=len(g),hxx=g.hxx.median(),
            fx_minus_xb=np.nanmedian(g.fx-g.xb),fx_minus_xf=np.nanmedian(g.fx-g.xf),xf_minus_xb=np.nanmedian(g.xf-g.xb),
            cx_minus_xb=np.nanmedian(g.cx-g.xb),rx_minus_xb=np.nanmedian(g.rx-g.xb),
            jit_fx=np.nanstd(np.diff(g.fx)) , jit_xb=np.nanstd(np.diff(g.xb)), jit_xf=np.nanstd(np.diff(g.xf)),jit_cx=np.nanstd(np.diff(g.cx)))))
        print(run); print(g.round(3).to_string())
