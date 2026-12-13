"""Per-update trace of the R2 H2 M5 filter for one run: s/r innovations, NIS, gate, heading correction per seed.
usage: python -I trace_b.py <recal code dir> <stage> <out pkl> <run> <cal> <kappa_s> [basis]
  env OBS_CAL=<cal> use that calibration's s,  RSS_CAL=<cal> use that calibration's R_ss,  FAR_OFF=1 upstream s_far_off
The only change to the filter is one logging line inserted before the state update; the update itself is untouched.
This study (summarize_trace.py reads these):
  cur.pkl     <..> B CURRENT 7.309          pri.pkl  <..> B PRIMARY 9.135331488660945
  pri_fix.pkl <..> B PRIMARY 7.309          v3.pkl   <V3 code dir> B PRIMARY 9.107716020165526"""
import os, sys
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np, pandas as pd
CODE, STAGE, OUTP = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]); RUN, CAL, KAP = sys.argv[4], sys.argv[5], float(sys.argv[6]); OBS = os.environ.get("OBS_CAL", CAL)
BASIS = sys.argv[7] if len(sys.argv) > 7 else "R2"
os.environ["OPENBLAS_NUM_THREADS"] = "1"; sys.path.insert(0, str(CODE))
import run_recal_ekf as R
with TemporaryDirectory(prefix="trace_", dir=STAGE.parent) as d:
    rs = R.baseline(STAGE, Path(d))
    old = "                K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]\n"
    assert rs.src.count(old) == 1
    new = ("                _e=wrap(St[:,2]-tp(row.t)); LOG.append(dict(t=row.t,q=q,zm=float(zm),nu=nu.copy(),Sn=Sn.copy(),ni=ni.copy(),ok=ok.copy(),"
           "dpsi=np.where(ok,PH[:,2]/Sn*nu,0.0),e0=_e.copy(),Rv=np.broadcast_to(Rv,(S,)).astype(float).copy(),xt=float(tx(row.t)),xe=St[:,0].copy(),Ppp=P[:,2,2].copy(),hv=np.asarray(hv,float).copy()))\n" + old)
    ns = dict(rs.run_ekf5f.__globals__); LOG = []; ns["LOG"] = LOG
    exec(compile(rs.src.replace(old, new), "<traced>", "exec"), ns); ekf = ns["run_ekf5f"]
    policies, _ = R.station_policies(CODE / "out", rs)
    u, truth, x, obs = R.drive_input(CODE / "out", STAGE, rs, RUN)
    i = R.CALIBRATIONS.index(OBS); geometry, rss = policies[CAL, "M5"]; rss = policies[os.environ.get("RSS_CAL", CAL), "M5"][1]
    basis = dict((b, (s, e)) for b, s, e, _ in R.segment_definitions(rs, RUN, x, truth))
    t0, t1 = basis[BASIS]
    per, ex, tr, traces = ekf(U=u, X=x.assign(s=obs[:, i]), Tr=truth, model=geometry, arm="H2", t0=t0, t1=t1, rss=rss,
                              rrr=rs.RR["elev"], dyf=R.DYF, variant="A", kappa_s=KAP, zupt=True, s_far_off=os.environ.get("FAR_OFF")=="1")
    pd.to_pickle(dict(run=RUN, cal=CAL, kappa=KAP, basis=BASIS, t0=t0, t1=t1, AXd=rs.AXd, per=per, ex=ex, t=traces[0], eh=traces[1], log=LOG,
                      truth=truth, zone_of=None), OUTP)
    print(RUN, "obs", OBS, "model", CAL, "rss", os.environ.get("RSS_CAL", CAL), rss, KAP, BASIS, "head_rmse median", float(np.median(per.head_rmse)), "nis_s", ex["nis_s"], "rej_s", ex["rej_s"])
