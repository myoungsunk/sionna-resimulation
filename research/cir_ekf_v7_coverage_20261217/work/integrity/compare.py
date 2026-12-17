"""Descriptive calculations from frozen tables only. No EKF or RF replay."""
import csv, hashlib, statistics
from pathlib import Path
out = Path(__file__).resolve().parents[2] / "outputs"
def read(file):
    p = out / file
    print(file, hashlib.sha256(p.read_bytes()).hexdigest())
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
cal = read("SIM_coverage95/calibration.csv")
dr = read("SIM_coverage95/by_drive.csv")
master = read("CIR_coverage95/by_drive.csv")
summ = read("CIR_coverage95/summary.csv")
use = {'Real_C6':'C6_PRIMARY','Real_SG0':'SG000','Real_r_only':None,'RT_Full_C6':None,'RT_SG0':None}
lev = [50.,68.27,80.,90.,95.,99.]
table=[]
for row in dr:
    method=row["method"]
    run=row["run"]
    if method not in use: continue
    sub = [r for r in cal if r["run"]==run and r["method"]==method]
    assert sorted(float(c["nominal_pct"]) for c in sub)==lev
    values = {float(c["nominal_pct"]):float(c["empirical_pct"]) for c in sub}
    assert all(values[l]<=values[u] for l,u in zip(lev,lev[1:]))
    n=int(row["n_total"])
    misses=n-int(row["yaw_hits"])
    assert n==int(row["n"])*int(row["nseeds"])
    assert abs((1-misses/n)*100-values[95])<1.e-8
    if use[method]:
        m,=[r for r in master if r['run']==run and r['method']==use[method]]
        assert abs(float(m["yaw_pct"])-values[95])<1.e-8
        assert abs(float(m["head_rmse_med_deg"])-float(row['rmse_deg']))<1.e-8
    mae=statistics.mean(abs(y-values[y]) for y in lev)
    print(run,method, f"avg_abs_gap={mae:.4f} pp", "outside95",misses, "of",n)
    table.append(dict(run=run,method=method,epochs=int(row['n']),seeds=int(row["nseeds"]),seed_times=n,**{f"yaw_cov_{l:g}_pct":round(values[l],6) for l in lev},yaw_six_level_mean_abs_gap_pp=round(mae,6),yaw_abs_gap95_pp=round(abs(values[95]-95),6),yaw_outside95_seed_times=misses,mean_yaw_half_width95_deg=row['yaw_half_deg'],median_yaw_rmse_deg=row['rmse_deg'],xy_cov95_pct=row['xy_pct'],pose_cov95_pct=row['pose_pct']))
assert len(table)==10
for r in summ:
    if r["method"] not in ('C6_PRIMARY','SG000'): continue
    sub=[d for d in master if d["method"]==r["method"] and (r['cohort']=='All8' or (r['cohort']=='R13')==(d['run'] in ['B','C2']))]
    assert len(sub)==int(r['n_runs'])
    for k in ('yaw','xy','pose'):
        assert abs(statistics.mean(float(d[k+'_pct']) for d in sub)-float(r[k+'_macro_pct']))<1.e-8
with (out / "integrity_calibration.csv").open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(table[0]))
    w.writeheader()
    w.writerows(table)

