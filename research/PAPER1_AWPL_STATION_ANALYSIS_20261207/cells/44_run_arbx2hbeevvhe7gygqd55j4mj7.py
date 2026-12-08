# cell 44 | run run_arbx2hbeevvhe7gygqd55j4mj7 | status succeeded | admitted 2026-12-07T12:15:19.190Z
# 이전 일반 복도 simulation 결과 파일 구조 확인
# group: RT(F6 실측 map) vs 측정 vs 이전 복도 simulation
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import numpy as np, os
p="/home/claude/fig3/obs.npz"; print(os.path.exists(p))
if os.path.exists(p):
    d=np.load(p); 
    for k in d.files: print(k, d[k].shape, d[k].dtype, np.round(np.ravel(d[k])[:6],3))

