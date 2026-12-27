"""사후 진단. 판정에 쓰지 않는다."""
from evalg import *
import json
P_ = json.loads((G/'out/picked_levels.json').read_text()); L = []
for h, tr in SPLIT:
    c = fit(tr, P_[h]['P'], P_[h]['R']); S = [generate(h, 0, i, c) for i in range(40)]; E = [resid(h, o)[0] for o in S]; e0 = resid(h)[0]; al = np.concatenate(E); self_ = [ks(e, al) for e in E]; es, er, _, _ = resid(h)
    q = slots(h); a, b, _, _ = power(h, 0); d = np.abs(a-b); v = [np.nanmean(x[np.isfinite(x)]) for x in E]
    L.append(dict(held=h, KS_real_vs_pool=ks(e0, al), KS_synset_vs_pool_med=np.median(self_), KS_synset_p95=np.percentile(self_, 95), sets_below_0p10=np.mean(np.array(self_) <= .1), s_resid_mean_real=np.nanmean(es), s_resid_mean_syn=np.mean(v), s_resid_mean_syn_sd=np.std(v), KS_centered=ks(e0-np.nanmean(e0), np.concatenate([x-np.nanmean(x) for x in E])),
        miss_real=resid(h)[2].mean(), miss_syn=np.mean([resid(h, o)[2].mean() for o in S]), weak_port_real_p05=np.nanpercentile(np.fmin(meas(h).P_A, meas(h).P_B), 5), weak_port_syn_p05=np.nanpercentile(np.concatenate([np.fmin(o.pA_dbm, o.pB_dbm) for o in S]), 5), r_mean_real=np.nanmean(er), r_mean_syn=np.mean([np.nanmean(resid(h, o)[1]) for o in S]), rbias_sd=c['rbias_sd'], range_slope_real=np.polyfit((q.rho**2/q.L**2)[q.txn % 2 == 0][np.isfinite(er)], er[np.isfinite(er)], 1)[0]))
    for r in tr: print(h, '맞춤 경로', r, '누락 실측', resid(r)[2].mean().round(4), '합성', np.mean([resid(r, generate(r, 0, i, c))[2].mean() for i in range(20)]).round(4))
T = pd.DataFrame(L); T.to_csv(G/'out/posthoc.csv', index=False, float_format='%.5g'); print(T.set_index('held').T.round(4).to_string())
