# cell 00 | run run_6kg12rpnar3pdafpxfd0352q19 | status succeeded | admitted 2026-12-07T06:27:57.777Z
# 측정 융합 곡선 CSV 구조 확인과 station별 s(ψ) 3-파라미터 적합
# group: Fig. 3 측정 응답: station별 3-parameter fit, simulation 이동 겹치기
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import pandas as pd, numpy as np, json
U='/mnt/user-data/uploads/DATA_FUSION_20261206/'
f=pd.read_csv(U+'yaw_curves_fused.csv'); print(f.shape); print(list(f.columns)); print(f.head(3).T.iloc[:30])
print(f['value_kind'].unique() if 'value_kind' in f else '')
ps=pd.read_csv(U+'physical_stations.csv'); print(list(ps.columns)); 
ri=json.load(open(U+'run_info.json')); print(json.dumps(ri,ensure_ascii=False)[:1500])
pe=pd.read_csv(U+'power_extremes.csv'); print(list(pe.columns)); print(pe.iloc[:,:8].head(40).to_string())

