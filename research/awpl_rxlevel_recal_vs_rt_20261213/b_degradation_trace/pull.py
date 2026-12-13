"""Static heading pull of the s updates at the truth pose (no filter): r = s_obs - h(truth), g = dh/dpsi, R = R_ss (no kappa);
pull = sum(g r / R) / sum(g^2 / R) (deg) per |dx| bin, after the R2 start. Shows whether the M5 models disagree with the
drive s at the true pose, separately from what the filter does with it.
usage: python -I pull.py <recal code dir (published)> <V3 variant code dir> <stage>
writes pull_summary.csv here."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

os.environ["OPENBLAS_NUM_THREADS"] = "1"
HERE = Path(__file__).resolve().parent
P, V, STAGE = (Path(a).resolve() for a in sys.argv[1:4])
sys.path.insert(0, str(P))
import run_recal_ekf as R   # noqa: E402

rows = []
with TemporaryDirectory(prefix="pull_", dir=STAGE.parent) as d:
    rs = R.baseline(STAGE, Path(d))
    for tag, code in (("published", P), ("V3", V)):
        policies, _ = R.station_policies(code / "out", rs)
        for run in R.RUNS:
            u, truth, x, obs = R.drive_input(code / "out", STAGE, rs, run)
            r2 = dict(rs.bases(run, x, truth))["R2"]; m = (x.t >= r2).values
            xx, yy, psi = (np.interp(x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
            for i, cal in enumerate(R.CALIBRATIONS):
                if tag == "V3" and cal != "PRIMARY":
                    continue
                geo, rss = policies[cal, "M5"]
                h, hx, hp = geo.hs(xx, psi)
                Rz = rss[rs.zidx(xx - rs.AXd)] * rs.dyfac(yy - rs.AYd, R.DYF)
                rows.append(pd.DataFrame(dict(tag=tag, run=run, cal=cal, dx=xx - rs.AXd, s=obs[:, i], h=h, g=hp, R=Rz, use=m)))
D = pd.concat(rows); D = D[D.use & np.isfinite(D.s)]; D["r"] = D.s - D.h
D["bin"] = pd.cut(D.dx.abs(), [0, 0.4, 0.8, 1.2, 1.6, 2.0, 2.4, 3, 10], right=False).astype(str)


def agg(g):
    w = g.g ** 2 / g.R
    return pd.Series(dict(n=len(g), r_mean=g.r.mean(), r_rms=np.sqrt((g.r ** 2).mean()), info=w.sum(),
                          pull_deg=np.rad2deg((g.g * g.r / g.R).sum() / w.sum())))


A = pd.concat([D.groupby(["run", "tag", "cal", "bin"]).apply(agg, include_groups=False).reset_index(),
               D.groupby(["run", "tag", "cal"]).apply(agg, include_groups=False).reset_index().assign(bin="all")])
A = A.reset_index(drop=True)
tot = A[A.bin == "all"].set_index(["run", "tag", "cal"])["info"]
A["info_share"] = A["info"].values / tot.loc[list(zip(A.run, A.tag, A.cal))].values
A.to_csv(HERE / "pull_summary.csv", index=False)
pd.set_option("display.width", 250)
print(A[A.tag.eq("published") & A.cal.isin(["CURRENT", "PRIMARY"])].round(3).to_string(index=False))
