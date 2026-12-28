"""Single-path template fit per probe (sweep): A = argmin over tau of LS fit of g(n-tau)*a in window fp-3..fp+7; P=|a|^2 (c/rxpacc units)."""
import pickle,sys,numpy as np
T=pickle.load(open('/home/user/work/cir/tmpl.pkl','rb')); U=T['U']; pk=T['pk']
TM=sys.argv[1] if len(sys.argv)>1 else 'sym'
if TM=='sym': gf=T['gsym']/T['gsym'][pk]; SUP=6.0
elif TM=='mean': gf=(T['g']*np.exp(-1j*np.angle(T['g'][pk]))).real/abs(T['g'][pk]); SUP=9.0
else:
    A=pickle.load(open(TM,'rb')); gf=A['g']; pk=A['pk']; U=A['U']; SUP=A.get('sup',6.0)
xf=(np.arange(len(gf))-pk)/U
def g(t): v=np.interp(t,xf,gf,left=0,right=0); return np.where(np.abs(t)<SUP,v,0)
L=pickle.load(open('sw_cir.pkl','rb'))
W=np.stack([x['w'] for x in L]).astype(complex)/np.array([x['rxpacc'] for x in L])[:,None]
fp=np.array([x['fp'] for x in L]); fr=fp-np.floor(fp)
n=np.arange(-3,8)                      # taps relative to floor(fp); window index 77..87
Y=W[:,77:88]; s2=np.mean(np.abs(W[:,0:60])**2,1)
dl=np.arange(-1.0,3.01,0.05)           # tau relative to fp
best=np.full(len(L),np.inf); P=np.zeros(len(L)); TAU=np.zeros(len(L))
for d in dl:
    G=g(n[None,:]-(fr[:,None]+d))       # (N,11)
    gg=np.sum(G*G,1)+1e-12; a=np.sum(G*Y,1)/gg
    r=np.sum(np.abs(Y-a[:,None]*G)**2,1); m=r<best
    best[m]=r[m]; P[m]=np.abs(a[m])**2; TAU[m]=d
F=np.array([x['f'] for x in L],float); pf=(F**2).sum(1)/np.array([x['rxpacc'] for x in L])**2
pickle.dump(dict(rx_hw=np.array([x['rx_hw'] for x in L]),row=np.array([x['row'] for x in L]),txn=np.array([x['txn'] for x in L]),
    ctrl=np.array([x['ctrl'] for x in L]),typ=np.array([x['typ'] for x in L]),P=P,tau=TAU,chi=best/(s2*11),pf=pf,fp_dbm=np.array([x['fp_dbm'] for x in L])),open(f'sp_{TM.split("/")[-1].replace(".pkl","")}.pkl','wb'))
print(TM,'N',len(L),'tau med',np.median(TAU),'chi2/dof med',np.median(best/(s2*11)),'corr(P,pf)',np.corrcoef(P,pf)[0,1])
