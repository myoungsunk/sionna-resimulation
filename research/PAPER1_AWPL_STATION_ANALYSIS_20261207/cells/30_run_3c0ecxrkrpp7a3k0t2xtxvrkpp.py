# cell 30 | run run_3c0ecxrkrpp7a3k0t2xtxvrkpp | status succeeded | admitted 2026-12-07T10:02:48.769Z
# summary.json·point.json에 clock 재계산에 필요한 값이 있는지 확인
# group: clock offset(CI vs timestamp), heading별 range bias의 재현성
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import json
def walk(o, pre="", depth=0, out=None):
    out = [] if out is None else out
    if isinstance(o, dict):
        for k,v in list(o.items())[:60]:
            t = type(v).__name__ + (f"[{len(v)}]" if isinstance(v,(list,dict,str)) else "")
            out.append("  "*depth+f"{k}: {t}")
            if depth<3: walk(v, pre+k+".", depth+1, out)
    elif isinstance(o, list) and o and depth<4:
        out.append("  "*depth+f"[0] of {len(o)}: {type(o[0]).__name__}"); walk(o[0], pre, depth+1, out)
    return out
for f in ["/mnt/user-data/uploads/mode6_rf/summary.json","/mnt/user-data/uploads/mode6_rf/P001/capture/route_402790574/point_0001/attempt_01/point.json","/mnt/user-data/uploads/mode6_rf/P001/capture/route_402790574/point_0001/attempt_01/logical_pairs.json"]:
    s=open(f).read(); j=json.loads(s); print("\n=====",f.split("/")[-1], len(s)); print("\n".join(walk(j)[:130]))
    for k in ("fast_timestamps","ci_corrected_ppm","aba_clock_ppm","aba_tx","t_resp_rx","tof_ci"): print(k, s.count(k))

