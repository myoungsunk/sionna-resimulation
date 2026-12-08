# cell 28 | run run_43vn6aadc5nes0g0k5j6sx9p6w | status succeeded | admitted 2026-12-07T09:55:09.920Z
# rf_probes_r5.csv 구조 확인 (반복 attempt 식별용)
# group: clock offset(CI vs timestamp), heading별 range bias의 재현성
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, numpy as np
D="/mnt/user-data/uploads/DATA_FUSION_20261206/"
pd.set_option("display.width",250); pd.set_option("display.max_columns",50)
p=pd.read_csv(D+"rf_probes_r5.csv", low_memory=False)
print(p.shape); print(p.head(6).to_string())
print(p.new_name.nunique()); print(p.groupby("new_name").agg(n=("txn","size"),nd=("rf_dir","nunique")).to_string())
print(p.probe.value_counts().to_dict(), p.route.value_counts().to_dict(), p.pair_leg.value_counts().to_dict())

