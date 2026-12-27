"""엔진 확인: 257·65 주파수로 run6 예측 재현, 보정 매개변수의 뜻. -> out/engine_check.csv"""
from engine import *
import sys, time
d = data(); C = []; print(len(d), d.groupby('run').size().to_dict()); add = lambda n, v, t: C.append(dict(check=n, value=float(v), tol=t, ok=bool(v <= t)))
for ffd in ('old', 'new'):
    for fix in (0, 1):
        ref = d[f"{ffd}_{'fix' if fix else 'orig'}"].values
        for st, tol in ((1, 1e-5), (4, 5e-3)):
            m = Model(ffd, fix, d, st); t = time.time(); s = simulate(m, {}); add(f'{ffd} fix{fix} 주파수 {m.n}개: run6 과 최대차', np.abs(s-ref).max(), tol); add(f'{ffd} fix{fix} 주파수 {m.n}개: RMSE 차', abs(np.sqrt(np.mean((d.s6-s)**2))-np.sqrt(np.mean((d.s6-ref)**2))), 1e-4); print(time.time()-t)
m = Model('new', 1, d); s0 = simulate(m, {})
a = simulate(m, dict(ax=.1)); m2 = Model('new', 1, d.assign(x=d.x-.1)); add('앵커 +10 cm 와 태그 −10 cm 가 같은가', np.abs(a-simulate(m2, {})).max(), 1e-4)
g = 1.7; b = simulate(m, dict(g=g)); L = lambda s: 10*np.log10((1+s)/(1-s)); k = np.abs(s0) < .98; add('이득 g 가 로그비를 g dB 옮기는가', np.abs(L(b)-L(s0)-g)[k].max(), 1e-3); add('|c|=1 결합이면 s=0', np.abs(simulate(m, dict(cm=1.))).max(), 1e-4)
i = 100; e = simulate(m, dict(tag=5.)); m3 = Model('new', 1, d.assign(yaw=d.yaw+np.deg2rad(5))); add('태그 yaw 오프셋 = 자세 yaw 이동', np.abs(e-simulate(m3, {})).max(), 1e-6)
C = pd.DataFrame(C); C.to_csv(R/'out/engine_check.csv', index=False); print(C.to_string()); sys.exit(int(not C.ok.all()))
