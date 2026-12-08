# cell 25 | run run_mebcbq2j55yz17cyns7hz51knh | status succeeded | admitted 2026-12-07T09:44:29.599Z
# leading-edge 검출을 왼쪽부터 첫 crossing으로 바꿔 재계산하고 estimator별 heading 의존성·거리 의존성 통계
# group: P_A+P_B 합성 leading-edge ranging 검증 (11 station)
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import struct, zlib, json, os, glob, re, numpy as np, pandas as pd
WIRE = struct.Struct('<IBBHIIII'); MAGIC = struct.pack('<I', 0x35424652)
def frames(path):
    b = open(path,'rb').read(); i = 0; out=[]
    while True:
        i = b.find(MAGIC, i)
        if i < 0 or i+WIRE.size > len(b): break
        magic, ver, kind, hb, seq, jb, rb, crc = WIRE.unpack(b[i:i+WIRE.size])
        if ver!=1 or hb!=WIRE.size or jb>200000 or rb>1000000 or i+WIRE.size+jb+rb>len(b): i+=1; continue
        body = b[i+WIRE.size:i+WIRE.size+jb+rb]
        if (zlib.crc32(body, zlib.crc32(b[i:i+20])) & 0xffffffff)!=crc: i+=1; continue
        try: obj=json.loads(body[:jb].decode())
        except Exception: i+=1; continue
        out.append((obj, body[jb:])); i += WIRE.size+jb+rb
    return out
NS, CB = 992, 3968; TS = 1e9/(2*499.2e6); TICK = 1e9/(128*499.2e6); M40 = 1<<40; C = 0.299792458
def wrap(d): return ((d + M40//2) % M40) - M40//2
def cir(raw, slot):
    a = np.frombuffer(raw[slot*CB:(slot+1)*CB], dtype='<i2').astype(float).reshape(-1,2); return a[:,0]+1j*a[:,1]
UP = 16
def upmag2(h):
    H = np.fft.fft(h); n=len(h); Z=np.zeros(n*UP,complex); Z[:n//2]=H[:n//2]; Z[-n//2:]=H[-n//2:]
    return (np.abs(np.fft.ifft(Z))*UP)**2
tg = np.arange(-15, 10.0001, 0.05); i_s, i_lo, i_hi = np.searchsorted(tg,-5), np.searchsorted(tg,-3), np.searchsorted(tg,6)
def first_cross(P, thr):
    seg = P[i_s:i_hi] >= thr
    if not seg.any() or seg[0]: return np.nan
    j = i_s + np.argmax(seg)
    return tg[j-1] + (thr-P[j-1])/(P[j]-P[j-1])*0.05
def edge(P, lev_db): return first_cross(P, P[i_lo:i_hi].max()*10**(-lev_db/10))
def edge_abs(P, k=20.0): return first_cross(P, k*np.median(P[tg<-6]))
U="/mnt/user-data/uploads/"
stations = {"campaign/P002":2.3551,"campaign/P005":3.2513,"campaign/P008":4.1548,"campaign/P010":4.7547,"campaign/P011":5.0705,
            "campaign_p012/P001":5.3586,"campaign_p013/P001":5.6731,"campaign_p013/P002":5.9763,"campaign_p013/P004":6.5852,
            "campaign_p013/P008":7.7781,"campaign_p023/P002":9.0096}
rows=[]
for st,x in stations.items():
    root = U+"mode6_rf/" if st=="campaign_p012/P001" else U+"data/"+st+"/F6_execute_E1/collection/capture/mode6_rf/"
    for f in sorted(glob.glob(root+"P*/capture/route_*/point_0001/attempt_01/tag_raw.rfb5")):
        d = re.search(r"mode6_rf/(P\d+)(_R2)?/", f); hd = 10*(int(d.group(1)[1:])-1)
        for obj, raw in frames(f):
            if obj.get('event')!='RESULT' or obj.get('role')!='tag' or not obj.get('ok'): continue
            pr = [e for e in obj.get('rx',[]) if e.get('cir_slot',-1)>=0 and e.get('received')]
            if len(pr)!=3 or obj.get('range_direct_m') is None or len(raw)<3*CB: continue
            txs = obj['aba_tx']; outp, midp = pr[0]['type'][0], pr[1]['type'][0]
            if pr[2]['type'][0]!=outp or midp==outp: continue
            r0,r1,r2 = [e['rx_hw'] for e in pr]
            d_mid = (wrap(r1-r0) - wrap(txs[1]-txs[0])/wrap(txs[2]-txs[0])*wrap(r2-r0))*TICK
            Pout = 0
            for e in (pr[0], pr[2]):
                t = (np.arange(NS*UP)/UP - e['fp_index'])*TS
                Pout = Pout + 0.5*np.interp(tg, t, upmag2(cir(raw,e['cir_slot']))/e['rxpacc']**2)
            e = pr[1]; t = (np.arange(NS*UP)/UP - e['fp_index'])*TS + d_mid
            P = {outp: Pout, midp: np.interp(tg, t, upmag2(cir(raw,e['cir_slot']))/e['rxpacc']**2)}
            fp = {outp: np.mean([pr[0]['fp_dbm'],pr[2]['fp_dbm']]), midp: pr[1]['fp_dbm']}
            rec = dict(st=st, x=x, hd=hd, out=outp, r_out=obj['range_direct_m'], d_mid=d_mid, fpA=fp['A'], fpB=fp['B'],
                       pkA=10*np.log10(P['A'][i_lo:i_hi].max())-113.77, pkB=10*np.log10(P['B'][i_lo:i_hi].max())-113.77)
            for name,PP in (("sum",P['A']+P['B']),("A",P['A']),("B",P['B'])):
                rec[f"T_{name}6"]=edge(PP,6); rec[f"T_{name}10"]=edge(PP,10); rec[f"T_{name}abs"]=edge_abs(PP)
            rows.append(rec)
df = pd.DataFrame(rows)
wd = os.environ.get("CS_WORKDIR",".")+"/.cache"; os.makedirs(wd, exist_ok=True); df.to_csv(wd+"/cir_sum_txn.csv", index=False)
df = df[(df.r_out>1)&(df.r_out<8)].copy()
H=1.568; df["rho"]=(df.x-5.3586).abs(); df["d0"]=np.sqrt(H**2+df.rho**2)
strongA = df.fpA>=df.fpB; out_strong = (df.out=='A')==strongA
gap = (df.fpA-df.fpB).abs()
lde_A = np.where(df.out=='A', 0.0, df.d_mid); lde_B = np.where(df.out=='B', 0.0, df.d_mid)   # LDE arrival of each port on common axis (ns)
T = {}
T["leg (LDE)"] = np.zeros(len(df))
T["strong (LDE)"] = np.where(strongA, lde_A, lde_B)
T["weak (LDE)"] = np.where(strongA, lde_B, lde_A)
w = np.clip((gap-0)/6,0,1); T["blend (LDE)"] = w*T["strong (LDE)"] + (1-w)*0.5*(lde_A+lde_B)
for lv in ("6","10","abs"):
    T[f"strong port, -{lv}" if lv!="abs" else "strong port, abs"] = np.where(strongA, df[f"T_A{lv}"], df[f"T_B{lv}"])
    T[f"weak port, -{lv}" if lv!="abs" else "weak port, abs"] = np.where(strongA, df[f"T_B{lv}"], df[f"T_A{lv}"])
    T[f"SUM, -{lv}" if lv!="abs" else "SUM, abs"] = df[f"T_sum{lv}"].values
for k,v in T.items(): df["b|"+k] = df.r_out + C*np.asarray(v) - df.d0
cols=[c for c in df.columns if c.startswith("b|")]
def summ(sub, label):
    out=[]
    for c in cols:
        v = sub[["st","hd",c]].dropna()
        hm = v.groupby(["st","hd"])[c].median()
        stm = hm.groupby("st").median()
        hsd = hm.groupby("st").std().median(); span = (hm.groupby("st").max()-hm.groupby("st").min()).median()
        resid = v[c] - v.set_index(["st","hd"]).index.map(hm).values
        mad = np.median(np.abs(resid)); outl = np.mean(np.abs(v[c]-v["st"].map(stm))>0.3)*100
        out.append(dict(estimator=c[2:], b_med=stm.median(), heading_sd=hsd, heading_span=span, within_MAD=mad, outlier_pct=outl, station_sd=stm.std(), nan_pct=100*sub[c].isna().mean()))
    print(f"\n== {label}: {sub.st.nunique()} stations, {len(sub)} txns =="); print(pd.DataFrame(out).round(3).to_string(index=False))
summ(df[df.rho<0.7], "near nadir (|dx|<0.7 m)")
summ(df[(df.rho>=0.7)&(df.rho<2.6)], "mid (0.7-2.6 m)")
summ(df[df.rho>=2.6], "far (>=2.6 m)")
summ(df, "all")
# station medians vs distance
tab = df.groupby(["st","x"])[["b|leg (LDE)","b|strong (LDE)","b|SUM, -6","b|SUM, -10","b|SUM, abs","b|strong port, -6","b|strong port, -10"]].median().reset_index().sort_values("x")
tab["dx"]=tab.x-5.3586; print("\nstation medians of b (m):"); print(tab.drop(columns="st").round(3).to_string(index=False))
# per-heading medians at nadir
nd = df[df.st=="campaign_p012/P001"]; print("\nnadir, per heading medians:")
print(nd.groupby("hd")[["fpA","fpB","pkA","pkB","b|leg (LDE)","b|strong (LDE)","b|weak (LDE)","b|SUM, -6","b|SUM, -10","b|strong port, -6","b|weak port, -6"]].median().round(3).to_string())
df.to_csv(wd+"/cir_sum_txn_b.csv", index=False)

