import numpy as np,pandas as pd,pickle,sys
D=pickle.load(open('sweep_win.pkl','rb')); Y=D['Y']; meta=D['meta']; P=D['P']; PRE=D['PRE']
U=16; Ts=1/(2*499.2e6)*1e9; C=0.299792458
import os
WA,WB=int(os.environ.get('WA',-6)),int(os.environ.get('WB',14))
Y=Y[:,WA+PRE:WB+PRE+1]; N=Y.shape[1]; n=np.arange(WA,WB+1)          # tap index relative to i0
T0,T1=-8,24; M=(T1-T0)*U                  # template grid t in [T0,T1)
def geoD(rho,ht=0.232,ha=1.8): return (np.sqrt(rho**2+(ha+ht)**2)-np.sqrt(rho**2+(ha-ht)**2))/C/Ts
P['rho']=np.hypot(P.dx_m,P.dy); P['Dg']=geoD(P.rho.values)
meta['D']=P.Dg.values[meta.pose.values]
SUP=(float(os.environ.get('S0',-3)),float(os.environ.get('S1',10)))
TAU=np.arange(-3*U,4*U+1)                 # tau grid (units 1/U taps) relative to i0
def samp(g,tidx):                          # g sampled at grid index tidx (int array), 0 outside
    m=tidx-T0*U; ok=(m>=0)&(m<M); out=np.zeros(tidx.shape,complex); out[ok]=g[m[ok]]; return out
def fit(g,model,Dfix=None,DGRID=None,idx=None):
    """per probe VarPro grid search. model: L1, G2 (Delta=geometry), F2 (Delta free on DGRID)"""
    idx=np.arange(len(Y)) if idx is None else idx
    out=dict(tau=np.zeros(len(idx)),D=np.zeros(len(idx)),a=np.zeros((len(idx),2),complex),rss=np.zeros(len(idx)))
    mm=meta.iloc[idx]
    for pose,ii in mm.groupby('pose').indices.items():
        Yi=Y[idx[ii]]
        if model=='L1': Ds=[None]
        elif model=='G2': Ds=[int(round(mm.D.values[ii[0]]*U))]
        else: Ds=list(DGRID)
        best=np.full(len(ii),np.inf); 
        for d in Ds:
            ti=n[None,:]*U-TAU[:,None]                 # (T,N)
            B1=samp(g,ti)
            if d is None: B=B1[:,:,None]
            else: B=np.stack([B1,samp(g,ti-d)],2)       # (T,N,k)
            G=np.einsum('tnk,tnl->tkl',B.conj(),B); Gi=np.linalg.pinv(G)
            z=np.einsum('tnk,pn->ptk',B.conj(),Yi)       # (P,T,k)
            a=np.einsum('tkl,ptl->ptk',Gi,z)
            rss=(np.abs(Yi)**2).sum(1)[:,None]-np.einsum('ptk,ptk->pt',z.conj(),a).real
            j=rss.argmin(1); r=rss[np.arange(len(ii)),j]; upd=r<best; best[upd]=r[upd]
            sel=np.arange(len(ii))[upd]
            out['tau'][ii[sel]]=TAU[j[upd]]; out['D'][ii[sel]]=0 if d is None else d
            aa=a[sel,j[upd]]; out['a'][ii[sel],:aa.shape[1]]=aa
            if aa.shape[1]==1: out['a'][ii[sel],1]=0
            out['rss'][ii[sel]]=r[upd]
    return out
def chi2(F,k,idx=None):
    idx=np.arange(len(Y)) if idx is None else idx
    s2=meta.s2.values[idx]; dof=2*N-k
    return F['rss']/(s2/2)/dof
def tmpl_update(F,idx,lam=30.0):
    """LS for g given tau,D,alpha. whitened by noise; second-difference smoothness"""
    w=1/np.sqrt(meta.s2.values[idx]); Yi=Y[idx]*w[:,None]
    ti=n[None,:]*U-F['tau'][:,None]; m1=(ti-T0*U).astype(int); m2=(ti-F['D'][:,None]-T0*U).astype(int)
    a1=F['a'][:,0][:,None]*w[:,None]; a2=F['a'][:,1][:,None]*w[:,None]
    A=np.zeros((M,M),complex); b=np.zeros(M,complex)
    for mm_,aa in ((m1,a1),(m2,a2)):
        ok=(mm_>=0)&(mm_<M); np.add.at(b,mm_[ok],(aa.conj()*Yi*np.ones_like(mm_))[ok] if False else (np.broadcast_to(aa,mm_.shape).conj()*Yi)[ok])
    for (ma,aa) in ((m1,a1),(m2,a2)):
        for (mb,ab) in ((m1,a1),(m2,a2)):
            ok=(ma>=0)&(ma<M)&(mb>=0)&(mb<M)
            np.add.at(A,(ma[ok],mb[ok]),(np.broadcast_to(aa,ma.shape).conj()*np.broadcast_to(ab,ma.shape))[ok])
    tg=np.arange(M)/U+T0; S=np.where((tg>=SUP[0])&(tg<=SUP[1]))[0]
    A=A[np.ix_(S,S)]; b=b[S]; D2=np.diff(np.eye(len(S)),2,0); scale=np.trace(A).real/len(S)
    g=np.zeros(M,complex); g[S]=np.linalg.solve(A+lam*scale*D2.T@D2,b)
    return g
def normalize(g,pk):
    return g*np.exp(-1j*np.angle(g[pk]))/abs(g[pk])
def init_abs():
    T=pickle.load(open('/mnt/project-files/cir_decomp_quick_20261214/tmpl_abs.pkl','rb'))
    gc=T['gc']; le=8*T['U']               # leading edge (half max) at 8U in that file
    g=np.zeros(M,complex); src=np.arange(len(gc))-le    # src time in 1/U units rel. leading edge
    m=src-T0*U; ok=(m>=0)&(m<M); g[m[ok]]=gc[ok]
    k=np.argmax(np.abs(g)); return g*np.exp(-1j*np.angle(g[k]))/abs(g[k]), k
