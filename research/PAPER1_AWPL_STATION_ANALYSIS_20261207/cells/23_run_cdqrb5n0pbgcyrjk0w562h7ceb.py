# cell 23 | run run_cdqrb5n0pbgcyrjk0w562h7ceb | status succeeded | admitted 2026-12-07T09:37:25.551Z
# station–campaign–원본 경로 대응표 확인
# group: P_A+P_B 합성 leading-edge ranging 검증 (11 station)
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, glob, os
D="/mnt/user-data/uploads/DATA_FUSION_20261206/"
pd.set_option("display.width",250); pd.set_option("display.max_columns",40); pd.set_option("display.max_rows",80)
ps=pd.read_csv(D+"physical_stations.csv"); print(ps.shape); print(ps.head(40).to_string())
for f in ["yaw_points.csv","rf_probes_r5.csv"]:
    df=pd.read_csv(D+f, nrows=5); print(f, list(df.columns))
yp=pd.read_csv(D+"yaw_points.csv")
print(yp.groupby(["station_id","attempt"]).agg(n=("rf_dir","size"), x0=("x0_m","median")).reset_index().to_string())

