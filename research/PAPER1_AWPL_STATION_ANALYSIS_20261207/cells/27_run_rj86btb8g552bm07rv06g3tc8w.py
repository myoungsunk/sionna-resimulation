# cell 27 | run run_rj86btb8g552bm07rv06g3tc8w | status succeeded | admitted 2026-12-07T09:54:32.398Z
# 포화 수준 대조와 clock offset(CI vs timestamp) 기반 range bias 가설 검정
# group: clock offset(CI vs timestamp), heading별 range bias의 재현성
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
TICK = 1e9/(128*499.2e6); M40 = 1<<40; C = 0.299792458; CB=3968
def wrap(d): return ((d + M40//2) % M40) - M40//2
U="/mnt/user-data/uploads/"
stations = {"campaign/P002":2.3551,"campaign/P005":3.2513,"campaign/P008":4.1548,"campaign/P010":4.7547,"campaign/P011":5.0705,
            "campaign_p012/P001":5.3586,"campaign_p013/P001":5.6731,"campaign_p013/P002":5.9763,"campaign_p013/P004":6.5852,
            "campaign_p013/P008":7.7781,"campaign_p023/P002":9.0096}
rows=[]; shown=False
for st,x in stations.items():
    root = U+"mode6_rf/" if st=="campaign_p012/P001" else U+"data/"+st+"/F6_execute_E1/collection/capture/mode6_rf/"
    for f in sorted(glob.glob(root+"P*/capture/route_*/point_0001/attempt_01/tag_raw.rfb5")):
        hd = 10*(int(re.search(r"mode6_rf/P(\d+)", f).group(1))-1)
        for obj, raw in frames(f):
            if obj.get('event')!='RESULT' or obj.get('role')!='tag' or not obj.get('ok') or obj.get('range_direct_m') is None: continue
            ft = obj.get('fast_timestamps'); tx=obj.get('aba_tx'); rx=obj.get('aba_rx')
            if not ft or not tx or not rx: continue
            if not shown:
                shown=True; ab=obj['anchor_block']; print("keys with 'ci'/'ppm':", {k:v for k,v in obj.items() if ('ci' in k or 'ppm' in k) and not isinstance(v,(dict,list))})
                poll=[e for e in obj['rx'] if e['type']=='POLL'][0]
                print("POLL: cir_slot", poll['cir_slot'], "fp_dbm", poll['fp_dbm'], "uncorr", poll['fp_dbm_uncorrected'], "f1-3", poll['f1'],poll['f2'],poll['f3'], "rxpacc", poll['rxpacc'])
                print("anchor_block keys:", list(ab.keys()))
            Tround = wrap(ft[3]-ft[0]); Treply = wrap(ft[2]-ft[1])
            eps_aba = wrap(rx[2]-rx[0])/wrap(tx[2]-tx[0]) - 1.0          # tag clock rate relative to anchor
            poll=[e for e in obj['rx'] if e['type']=='POLL'][0]
            pr=[e for e in obj['rx'] if e.get('cir_slot',-1)>=0]
            rows.append(dict(st=st,x=x,hd=hd,leg=obj['pair_leg'],t_us=obj['begin_us'],r_ci=obj['range_direct_m'],
                 Tround=Tround,Treply=Treply,eps_aba=eps_aba*1e6,eps_ci=obj['ci_corrected_ppm'],ci_raw=obj['ci_resp_ppm'],
                 poll_fp=poll['fp_dbm'],poll_fpu=poll['fp_dbm_uncorrected'],poll_rxl=poll['rx_dbm'],
                 anc_fp=obj['anchor_fp_dbm'], anc_fpu=obj['anchor_block']['fp_dbm_uncorrected'], anc_rx=obj['anchor_rx_dbm'],
                 poll_ci=poll.get('ci_ppm'), nprobe=len(pr)))
df=pd.DataFrame(rows); H=1.568; df["d0"]=np.sqrt(H**2+(df.x-5.3586)**2)
df=df[(df.r_ci>1)&(df.r_ci<8)].copy()
df["r_raw"]=C*TICK*(df.Tround-df.Treply)/2
# implied clock correction from firmware range
df["eps_fw"]=(df.Tround-df.Treply-2*df.r_ci/(C*TICK))/df.Treply*1e6
df["r_aba"]=C*TICK*(df.Tround-df.Treply*(1-df.eps_aba*1e-6))/2
df["r_aba2"]=C*TICK*(df.Tround-df.Treply*(1+df.eps_aba*1e-6))/2
for c in ("r_ci","r_aba","r_aba2"): df["b_"+c[2:]]=df[c]-df.d0
print(df[["r_raw","r_ci","r_aba","r_aba2","eps_aba","eps_ci","ci_raw","eps_fw","poll_ci","Treply"]].describe().T[["mean","std","min","max"]].round(3).to_string())
print("\ncorr eps_aba vs eps_ci:", round(df.eps_aba.corr(df.eps_ci),3), " regression eps_ci = a*eps_aba+c:", np.polyfit(df.eps_aba, df.eps_ci,1).round(3))
print("corr eps_fw vs eps_ci:", round(df.eps_fw.corr(df.eps_ci),4), np.polyfit(df.eps_ci, df.eps_fw,1).round(4))
df["deps"]=df.eps_ci-df.eps_aba
cap=df.groupby(["st","x","hd"]).agg(b_ci=("b_ci","median"),b_aba=("b_aba","median"),b_aba2=("b_aba2","median"),eps_aba=("eps_aba","median"),eps_ci=("eps_ci","median"),
     deps=("deps","median"),t=("t_us","median"),sd_ci=("b_ci","std"),sd_aba=("b_aba","std"),poll_fp=("poll_fp","median"),anc_fp=("anc_fp","median")).reset_index()
cap["b_ci_c"]=cap.b_ci-cap.groupby("st").b_ci.transform("median"); cap["deps_c"]=cap.deps-cap.groupby("st").deps.transform("median")
print("\nper-capture (station-centred): corr(b_ci, eps_ci-eps_aba) =", round(cap.b_ci_c.corr(cap.deps_c),3), " slope m/ppm:", np.polyfit(cap.deps_c,cap.b_ci_c,1).round(3), " expected slope c*Treply/2 =", round(C*TICK*df.Treply.median()/2*1e-6,3))
for c in ("b_ci","b_aba","b_aba2"):
    g=cap.groupby("st")[c]; print(f"{c}: station-median heading sd {g.std().median():.3f}, span {(g.max()-g.min()).median():.3f}; within-capture sd median {cap['sd_'+c[2:]].median() if 'sd_'+c[2:] in cap else float('nan'):.3f}; overall median {cap[c].median():.3f}")
print("\nby distance: heading sd of b_ci vs b_aba per station"); 
print(cap.groupby(["x"]).agg(n=("hd","size"),b_ci=("b_ci","median"),sd_ci=("b_ci","std"),b_aba=("b_aba","median"),sd_aba=("b_aba","std"),b_aba2=("b_aba2","median"),sd_aba2=("b_aba2","std"),eps_aba=("eps_aba","median"),deps_sd=("deps","std")).round(3).to_string())
nd=cap[cap.st=="campaign_p012/P001"].sort_values("t"); print("\nnadir captures in time order:"); print(nd[["hd","t","eps_aba","eps_ci","deps","b_ci","b_aba","poll_fp","anc_fp"]].round(3).to_string(index=False))
# saturation levels
sat=df[df.poll_fp>-77]; print("\nsaturated POLL: fp_dbm median %.1f, uncorrected %.1f, rx_dbm %.1f; anchor fp %.1f uncorr %.1f"%(sat.poll_fp.median(),sat.poll_fpu.median(),sat.poll_rxl.median(),sat.anc_fp.median(),sat.anc_fpu.median()))
df.to_csv(os.environ.get("CS_WORKDIR",".")+"/.cache/clock_txn.csv",index=False)

