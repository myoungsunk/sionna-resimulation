"""M5 station models near the far zone (|dx| >= 1.6 m) for CURRENT, PRIMARY and V3: per-station (s0, eta, psi0) and the
model h, dh/dx, dh/dpsi at |dx| 2.0-2.3 m for a set of headings.
usage: python -I curves.py <recal code dir (published)> <V3 variant code dir> <stage>
writes far_station_models.csv and far_model_curves.csv here. eta = hypot(ea, eb), psi0 = atan2(eb, ea)/2 from station_model_recal.csv."""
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

with TemporaryDirectory(prefix="cv_", dir=STAGE.parent) as d:
    rs = R.baseline(STAGE, Path(d))
    pol, _ = R.station_policies(P / "out", rs); pol3, _ = R.station_policies(V / "out", rs)
    far = rs.ST[np.abs(rs.ST.dx) >= 1.6][["station", "dx"]]
    rows = []
    for tag, code, cals in (("published", P, ("CURRENT", "PRIMARY")), ("V3", V, ("PRIMARY",))):
        S = pd.read_csv(code / "out" / "station_model_recal.csv").set_index(["calibration", "station"])
        for st, dx in far.itertuples(index=False):
            for c in cals:
                e0, ea, eb = S.loc[(c, st), ["e0", "ea", "eb"]].astype(float)
                rows.append(dict(source=tag, calibration=c, station=st, dx=dx, s0=e0, eta=np.hypot(ea, eb), psi0_deg=np.rad2deg(np.arctan2(eb, ea)) / 2))
    pd.DataFrame(rows).to_csv(HERE / "far_station_models.csv", index=False)
    psi = np.array([0, -45, -90, -135, -180, 90, 45], float)
    rows = []
    for dx in (2.0, 2.1, 2.2, 2.3):
        xx = np.full(len(psi), rs.AXd + dx)
        for tag, g in (("CURRENT", pol["CURRENT", "M5"][0]), ("PRIMARY", pol["PRIMARY", "M5"][0]), ("V3", pol3["PRIMARY", "M5"][0])):
            h, hx, hp = g.hs(xx, np.deg2rad(psi))
            for i, p in enumerate(psi):
                rows.append(dict(model=tag, dx=dx, psi_deg=p, h=h[i], dh_dx=hx[i], dh_dpsi=hp[i]))
    C = pd.DataFrame(rows); C.to_csv(HERE / "far_model_curves.csv", index=False)
pd.set_option("display.width", 200)
print(pd.read_csv(HERE / "far_station_models.csv").round(3).to_string(index=False))
print(C[C.dx == 2.0].round(3).to_string(index=False))
