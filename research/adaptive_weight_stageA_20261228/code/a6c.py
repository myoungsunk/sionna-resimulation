"""ADDED after A6: is the linear form the reason? Boosted trees on the same 18 inputs (and + RF), target D5(m = 4), leave one route group out; prediction only."""
from u5 import *; from sklearn.ensemble import HistGradientBoostingRegressor as HG
if __name__ == '__main__':
    SH, BR = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'branch')); rows = []
    for rf in (0, 1):
        for g in GROUPS:
            tr = [n for n in DR if GRP(n) != g]; A, Y, w, _ = data(SH, BR, tr, rf); y = np.concatenate(Y)[:, 2]; w = np.concatenate(w); lim = np.quantile(np.abs(y), .995); h = HG(max_iter=150, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=2000, l2_regularization=1., early_stopping=False, random_state=0).fit(np.concatenate(A), np.clip(y, -lim, lim), w/w.mean())
            for n in [q for q in DR if GRP(q) == g]: a, yy, _, _ = data(SH, BR, [n], rf); p = h.predict(a[0]); t = yy[0][:, 2]; rows.append(dict(inputs='18 + RF' if rf else '18', drive=n, corr=np.corrcoef(p, t)[0, 1], R2=1-((p-t)**2).mean()/t.var(), sign_right=(np.sign(p) == np.sign(t)).mean(), base_rate=max((t > 0).mean(), (t < 0).mean())))
    d = pd.DataFrame(rows); d.to_csv(RES/'a6c_trees.csv', index=False, float_format='%.6g'); print(d.round(3).to_string())
