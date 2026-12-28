import pickle, numpy as np
T=pickle.load(open('/mnt/project-files/cir_decomp_quick_20261214/tmpl_abs.pkl','rb'))
gc=T['gc']; U=T['U']; pk=T['pk']; gc=gc/np.abs(gc[pk])*np.exp(-1j*np.angle(gc[pk]))
tt=(np.arange(len(gc))-pk)/U   # taps relative to peak
def g(t): return np.interp(t,tt,gc.real,0,0)+1j*np.interp(t,tt,gc.imag,0,0)
def dg(t,h=1e-3): return (g(t+h)-g(t-h))/(2*h)
n=np.arange(-6,14).astype(float)   # observation taps around first path
TAP=1.0016
def fim(tau,D,a,b,sig,known_D=False):
    # params: tau, D, then for each port Re a, Im a, Re b, Im b
    cols=[]
    dtau=sum([0]);
    J=[]
    for p in range(2):
        g0=g(n-tau); g1=g(n-tau-D)
        row=dict(tau=-a[p]*dg(n-tau)-b[p]*dg(n-tau-D), D=-b[p]*dg(n-tau-D))
        J.append(row)
    names=['tau']+([] if known_D else ['D'])+[f'{c}{p}' for p in range(2) for c in ('ar','ai','br','bi')]
    M=[]
    for p in range(2):
        g0=g(n-tau); g1=g(n-tau-D); Z=np.zeros(len(n),complex)
        cols=[J[p]['tau']]+([] if known_D else [J[p]['D']])
        for q in range(2):
            cols+= [g0 if q==p else Z, 1j*g0 if q==p else Z, g1 if q==p else Z, 1j*g1 if q==p else Z]
        M.append(np.array(cols).T)
    M=np.vstack(M); F=2/sig**2*np.real(M.conj().T@M)
    return np.linalg.inv(F),names
rng=np.random.default_rng(0)
print('SNR dB, Delta(ns), |rho| -> CRB std: Delta [ns] | |rho_A| | rho_A-rho_B (complex abs) ; with Delta known: |rho_A|, rho_A-rho_B')
for snr in (31,37,45):
    sig=10**(-snr/20)
    for Dns in (0.5,1.0,1.5,2.5):
        for rm in (0.3,0.6):
            res=[]
            for k in range(200):
                ph=rng.uniform(0,2*np.pi,2); a=np.array([1.0,0.8]); rho=rm*np.exp(1j*ph)*np.array([1,0.8])  # port B rho differs
                b=a*rho; D=Dns/TAP
                out=[]
                for kd in (False,True):
                    C,nm=fim(rng.uniform(0,1),D,a,b,sig,kd); i=nm.index
                    # rho_p = b_p/a_p ; gradient wrt (ar,ai,br,bi)
                    def var_rho(p):
                        ia=[i(f'ar{p}'),i(f'ai{p}'),i(f'br{p}'),i(f'bi{p}')]
                        r=b[p]/a[p]; # d rho / d a = -b/a^2, d rho/ d b = 1/a  (complex); map to real params
                        da=-b[p]/a[p]**2; db=1/a[p]
                        G=np.array([[da.real,-da.imag,db.real,-db.imag],[da.imag,da.real,db.imag,db.real]])
                        return G,ia
                    GA,iA=var_rho(0); GB,iB=var_rho(1)
                    Cab=C[np.ix_(iA+iB,iA+iB)]; G=np.hstack([GA,-GB]); Cd=G@Cab@G.T
                    CA=GA@C[np.ix_(iA,iA)]@GA.T
                    sd=np.sqrt(np.trace(CA)); sdd=np.sqrt(np.trace(Cd))
                    sD=np.sqrt(C[1,1])*TAP if not kd else np.nan
                    out+= [sD,sd,sdd]
                res.append(out)
            r=np.nanmedian(np.array(res),0)
            print('%2d %.1f %.1f -> %.3f | %.3f | %.3f ; known: %.3f | %.3f'%(snr,Dns,rm,r[0],r[1],r[2],r[4],r[5]))
