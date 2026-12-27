"""k3a의 합성 표 생성기만 분리."""
import math, numpy as np
def table(n, seed=0, gain=1.5, dpol=1.2, pos=.95, out=-1, fail=-12, outage=-1., jit=1.):
    """평균 효과를 지정한 합성 블록. 단위는 도구의 출력 단위(deg, 비, %p, s)."""
    g = np.random.default_rng(seed); e = lambda s: jit*s*g.standard_normal(n); R=[]
    G,D,PP,O,F,T = gain+e(.2), dpol+e(.2), np.log(pos)+e(.02), out+e(.5), fail+e(1.), outage+e(.2)
    for i in range(n):
        h2=5.; h3=h2-G[i]; h10=8.; h1g=D[i]+h3+(h10-h2)
        R.append([f'b{i}','d1',*[100]*5,h10,h1g,h2,h3,.2,.2*math.exp(PP[i]),.5,.5+O[i]/100,.5,.5+F[i]/100,5.,5.+T[i]])
    return R
