"""R2 H2 M5 filter where the s updates inside a region use calibration ALT (its s, M5 station coefficients, R_ss and kappa_s)
and calibration BASE everywhere else. PARTS limits which of the three ALT pieces are swapped in.
usage: python -I swap.py <recal code dir> <stage> <run> <base cal> <base kappa> <alt cal> <alt kappa> <adx|trel> <lo> <hi>
       env PARTS=obs,model,R (default all), FAR_OFF=1 (upstream s_far_off: no s update at |dx| >= 2)
  adx : region lo <= |x_truth - AXd| < hi      trel : region lo <= t - t_R2 < hi
prints one line: RESULT key=value ... head_rmse_med=<median heading RMSE over seeds 10-29, deg>
The filter source is patched in three places only (observation, model call, R_ss); everything else is run_recal_ekf.run_ekf5f."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

os.environ["OPENBLAS_NUM_THREADS"] = "1"
CODE, STAGE = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
RUN, BASE, KB, ALT, KA, KIND, LO, HI = sys.argv[3], sys.argv[4], float(sys.argv[5]), sys.argv[6], float(sys.argv[7]), sys.argv[8], float(sys.argv[9]), float(sys.argv[10])
PARTS = os.environ.get("PARTS", "obs,model,R").split(",")
FAR_OFF = os.environ.get("FAR_OFF") == "1"
sys.path.insert(0, str(CODE))
import run_recal_ekf as R   # noqa: E402

with TemporaryDirectory(prefix="swap_", dir=STAGE.parent) as d:
    rs = R.baseline(STAGE, Path(d)); src = rs.src
    for a, b in (("zm=row.s\n", "_alt=SWAP(row.t); zm=(row.s2 if (_alt and 'obs' in PARTS) else row.s)\n"),
                 ("hv,hx,hp=model.hs(St[:,0],St[:,2])", "hv,hx,hp=(MODEL2 if (_alt and 'model' in PARTS) else model).hs(St[:,0],St[:,2])"),
                 ("else: Rv=kappa_s*rs(St[:,0],St[:,1])", "else: Rv=(KAP2*RSS2[zidx(St[:,0]-AXd)]*dyfac(St[:,1]-AYd,dyf) if (_alt and 'R' in PARTS) else kappa_s*rs(St[:,0],St[:,1]))")):
        assert src.count(a) == 1; src = src.replace(a, b)
    ns = dict(rs.run_ekf5f.__globals__)
    policies, _ = R.station_policies(CODE / "out", rs)
    u, truth, x, obs = R.drive_input(CODE / "out", STAGE, rs, RUN)
    r2 = dict(rs.bases(RUN, x, truth))["R2"]; t1 = min(x.t.max(), truth.t.max())

    def SWAP(t):
        v = abs(np.interp(t, truth.t, truth.x) - rs.AXd) if KIND == "adx" else t - r2
        return LO <= v < HI

    g2, rss2 = policies[ALT, "M5"]
    ns.update(PARTS=PARTS, SWAP=SWAP, MODEL2=g2, RSS2=rss2, KAP2=KA)
    exec(compile(src, "<swap>", "exec"), ns)
    gb, rssb = policies[BASE, "M5"]
    X = x.assign(s=obs[:, R.CALIBRATIONS.index(BASE)], s2=obs[:, R.CALIBRATIONS.index(ALT)])
    per, ex, *_ = ns["run_ekf5f"](U=u, X=X, Tr=truth, model=gb, arm="H2", t0=r2, t1=t1, rss=rssb, rrr=rs.RR["elev"], dyf=R.DYF,
                                  variant="A", kappa_s=KB, zupt=True, s_far_off=FAR_OFF)
    print(f"RESULT run={RUN} base={BASE} kappa_base={KB} alt={ALT} kappa_alt={KA} region={KIND} lo={LO} hi={HI} "
          f"parts={'+'.join(PARTS)} far_off={int(FAR_OFF)} nis_s={ex['nis_s']:.4f} rej_s={ex['rej_s']} head_rmse_med={np.median(per.head_rmse):.4f}")
