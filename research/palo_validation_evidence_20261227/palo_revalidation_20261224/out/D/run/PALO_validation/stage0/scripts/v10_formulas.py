import sympy as sp, numpy as np
L,e,a=sp.symbols('L e a',positive=True); R=lambda t:sp.Matrix([[sp.cos(t),-sp.sin(t)],[sp.sin(t),sp.cos(t)]]); v=(R(a+e)-R(a))*sp.Matrix([L,0])
assert sp.simplify(v.dot(v)-(2*L*sp.sin(e/2))**2)==0; print('||(R(psi+e)-R(psi))l|| = 2L sin(|e|/2) OK; L=2 m,5deg ->',400*np.sin(np.deg2rad(2.5)),'cm')
print('0.30 m + 17.45 cm =',30+400*np.sin(np.deg2rad(2.5)),'cm worst-case workpoint error allowed by the p.13 example limits')
# triangle inequality sufficiency (random)
r=np.random.default_rng(0); d=r.normal(size=(100000,2)); s=r.uniform(-np.pi,np.pi,100000); t=r.uniform(-np.pi,np.pi,100000); l=2*np.c_[np.cos(t+s)-np.cos(t),np.sin(t+s)-np.sin(t)]; assert (np.hypot(*(d+l).T)<=np.hypot(*d.T)+4*np.sin(abs(s)/2)+1e-12).all(); print('position limit + heading term is sufficient (triangle inequality) OK')
# minimality logic: two upper bounds may order opposite to the truth
prop=dict(true=4,upper=4); base=dict(true=3,upper=5); print('counterexample: heuristic upper bounds',prop['upper'],'<',base['upper'],'but true minima',prop['true'],'>',base['true'])
print('rule U_prop < LB_base => N*_prop<=U_prop<LB_base<=N*_base: valid')
# statistical minimum: a layout truly at p>=0.95 can still fail certification
from math import comb,log,ceil
def power(n,p,a): 
    tail=lambda k,q:sum(comb(n,j)*q**j*(1-q)**(n-j) for j in range(k,n+1)); k=next((k for k in range(n+1) if tail(k,.95)<=a),None); return 0 if k is None else tail(k,p)
for K in (1,100):
    n=ceil(log(.05/K)/log(.95))
    for p in (.97,.99,.999): print(f'K={K} strata, n={n}/stratum, true success {p}: P(one stratum certified)={power(n,p,.05/K):.3f}, all {K} independent strata={power(n,p,.05/K)**K:.2e}')
