# cell 42 | run run_kt9cksds42fhj3r5rta6pcv3j9 | status succeeded | admitted 2026-12-07T12:08:56.400Z
# RT 결과 파일 구성과 설정, 기존 비교 요약 확인
# group: RT(F6 실측 map) vs 측정 vs 이전 복도 simulation
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import json, numpy as np, pandas as pd
R="/mnt/user-data/uploads/F6_RT_INPUTS_FAFB12R5_20261207/"
pd.set_option("display.width",250); pd.set_option("display.max_columns",40)
print(open(R+"F6_RT_INPUTS.json").read()[:2700]); print(open(R+"M7_RT_CONFIG.json").read())
m=json.load(open(R+"results/RUN_MANIFEST.json")); print({k:(v if not isinstance(v,(list,dict)) else type(v).__name__+f"[{len(v)}]") for k,v in m.items()})
for k,v in m.items():
    if isinstance(v,dict): print(k, json.dumps(v)[:900])
Hf=np.load(R+"results/H_full.npy",mmap_mode="r"); Hl=np.load(R+"results/H_LoS.npy",mmap_mode="r"); f=np.load(R+"results/frequencies_hz.npy")
print("H_full",Hf.shape,Hf.dtype,"H_LoS",Hl.shape,"freq",f.shape,f[0]/1e9,f[-1]/1e9)
pw=pd.read_csv(R+"results/POWER.csv"); print(pw.shape); print(pw.head(4).to_string()); print(pw.describe().T.iloc[:,:4].round(3).head(25).to_string())
po=pd.read_csv(R+"F6_R5_RT_POSES_CANDIDATE.csv"); print(po.shape); print(po.head(4).to_string())
print(open(R+"F6_RX_COMPARISON_20261207/RX_SUMMARY.csv").read()); print(open(R+"F6_RX_COMPARISON_20261207/COMPARISON_MANIFEST.json").read()[:2600])
ba=pd.read_csv(R+"F6_RX_COMPARISON_20261207/RX_BY_ATTEMPT.csv"); print(ba.shape); print(ba.head(6).to_string())
mr=pd.read_csv(R+"F6_RX_COMPARISON_20261207/MATCHED_RX.csv"); print(mr.shape, list(mr.columns)); print(mr.head(3).to_string())

