"""Proposition 1: symbolic proof + brute force on the real headings."""
from lib import *
import sympy as sp
g,e,R,w,c0=sp.symbols('gamma eta R w c0',positive=True); p,p0,phi=sp.symbols('psi psi0 phi',real=True); M=sp.symbols('M',nonnegative=True)
u=p+g-p0; s=c0+e*sp.cos(2*u); h=sp.diff(s,p)
assert sp.simplify(h+2*e*sp.sin(2*u))==0
a=w*e**2/R
# one-sample identity w h^2/R = 2a{1-Re(exp(4j(psi-psi0)) exp(4j gamma))}; sum over i is linear, so it holds for A, m4
X4=sp.exp(4*sp.I*(p-p0))*sp.exp(4*sp.I*g); re4=(X4+sp.exp(-4*sp.I*(p-p0))*sp.exp(-4*sp.I*g))/2   # Re z=(z+conj z)/2
assert sp.simplify(sp.expand((w*h**2/R-2*a*(1-re4)).rewrite(sp.exp)))==0
# maximum: m4=M e^{j phi}; J/2A = 1-M cos(phi+4g); at g*=pi/4-phi/4 -> 1+M, J'=0, J''=-16M<=0
J=1-M*sp.cos(phi+4*g); gs=sp.pi/4-phi/4
assert sp.simplify(J.subs(g,gs)-(1+M))==0 and sp.simplify(sp.diff(J,g).subs(g,gs))==0 and sp.simplify(sp.diff(J,g,2).subs(g,gs)+16*M)==0
print('symbolic: identity, gamma*, J*=2A(1+|m4|) OK; m4=0 -> dJ/dgamma=0')
# table rows
k=sp.symbols('k',integer=True)
assert sp.simplify(sp.sin(2*(k*sp.pi/2+g))**2-sp.sin(2*g)**2)==0
assert sp.simplify(sp.sin(2*(sp.pi/4+k*sp.pi/2+g))**2-sp.cos(2*g)**2)==0
assert sp.solveset(sp.sin(2*g)**2-sp.cos(2*g)**2,sp.Symbol('gamma',positive=True),sp.Interval(-sp.pi/4,sp.pi/4))==sp.FiniteSet(-sp.pi/8,sp.pi/8)
x=np.deg2rad(np.arange(-45,45.0001,.001)); mm=np.minimum(np.sin(2*x)**2,np.cos(2*x)**2); print('row2 maximin',np.rad2deg(x[mm>mm.max()-1e-12]),mm.max())
t=sp.Symbol('t',real=True); assert sp.integrate(sp.exp(4*sp.I*t),(t,0,2*sp.pi))==0
print('row1 sin^2(2g) max at 45; row2 +-22.5 value 1/2; row3 m4=0 OK')
# brute force
d,G=load(); rows=[]
gg=np.deg2rad(np.arange(0,90,.001))
Eta=G['s']; th=np.deg2rad(PG)
# position dependent contrast/reference from 2nd harmonic of LoS pattern
c2=(profile(Eta,d.dx,d.dy)*np.exp(-2j*th)).mean(1)*2; eta=abs(c2); psi0=-np.angle(c2)/2   # s ~ eta cos(2psi-2psi0)
q=profile(G['Hs_g'],d.dx,d.dy); b=profile(G['ds_dpsi'],d.dx,d.dy)
fine=np.arange(0,360,.5); Q={}
for n,pf in (('q',q),('hpsi',b)): Q[n]=np.stack([np.einsum('ik,ik->i',Wper(PG,np.rad2deg(d.psi)+a),pf)**2/d.R for a in fine])
for r in ROUTES:
    i=(d.route==r).to_numpy(); psi=d.psi[i].to_numpy(); Ri=d.R[i].to_numpy()
    for name,a,ref in (('equal,psi0=0',np.ones(i.sum()),0.),('1/R,psi0=0',1/Ri,0.),('eta^2/R,psi0(x,y)',eta[i]**2/Ri,psi0[i])):
        m=np.sum(a*np.exp(4j*(psi-ref)))/a.sum(); f=(45-np.degrees(np.angle(m))/4)%90
        # direct brute-force objective, chunked, no closed form
        J=np.array([np.sum(4*a*np.sin(2*(psi+x-ref))**2) for x in gg[::50]]); x0=gg[::50][J.argmax()]
        loc=x0+np.deg2rad(np.arange(-.1,.1,.001)); J2=np.array([np.sum(4*a*np.sin(2*(psi+x-ref))**2) for x in loc]); bf=np.degrees(loc[J2.argmax()])%90
        dd=(bf-f+45)%90-45
        rows.append(dict(route=r,model=name,m4_abs=abs(m),formula=f,brute=bf,diff=dd,maxJ_rel=abs(J2.max()/(2*a.sum()*(1+abs(m)))-1)))
    for n in Q:
        m=Q[n][:,i].mean(1); lo=[fine[k*180:(k+1)*180][m[k*180:(k+1)*180].argmax()] for k in range(4)]
        print(r,'LoS pattern',n,'local best per 90deg sector',lo,'value',[round(m[k*180:(k+1)*180].max(),3) for k in range(4)])
z=pd.DataFrame(rows); z.to_csv(OUT/'v4_prop1.csv',index=False); print(z.to_string()); assert z['diff'].abs().max()<.01
print('psi0 range deg',np.percentile(np.degrees(psi0),[0,5,50,95,100]),'eta',np.percentile(eta,[0,5,50,95,100]))
