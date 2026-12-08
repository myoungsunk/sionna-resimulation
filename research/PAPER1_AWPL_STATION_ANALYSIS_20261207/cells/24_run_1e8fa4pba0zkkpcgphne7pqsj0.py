# cell 24 | run run_1e8fa4pba0zkkpcgphne7pqsj0 | status succeeded | admitted 2026-12-07T09:43:43.653Z
# 11개 station의 CIR에서 P_A+P_B 합성 leading-edge 검출과 LDE 기반 range 비교용 txn 표 생성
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
tg = np.arange(-15, 10.0001, 0.05); i_lo, i_hi = np.searchsorted(tg,-3), np.searchsorted(tg,6)
def edge(P, lev_db):
    ipk = i_lo + np.argmax(P[i_lo:i_hi]); thr = P[ipk]*10**(-lev_db/10)
    j = ipk
    while j>0 and P[j]>=thr: j-=1
    if j==0: return np.nan
    return tg[j] + (thr-P[j])/(P[j+1]-P[j])*0.05
def edge_abs(P, k=20.0):   # threshold = k x noise floor (median power before -6 ns)
    nz = np.median(P[tg<-6]); thr = k*nz; ipk = i_lo + np.argmax(P[i_lo:i_hi])
    if P[ipk] < thr: return np.nan
    j = ipk
    while j>0 and P[j]>=thr: j-=1
    return tg[j] + (thr-P[j])/(P[j+1]-P[j])*0.05
U="/mnt/user-data/uploads/"
stations = {"campaign/P002":2.3551,"campaign/P005":3.2513,"campaign/P008":4.1548,"campaign/P010":4.7547,"campaign/P011":5.0705,
            "campaign_p012/P001":5.3586,"campaign_p013/P001":5.6731,"campaign_p013/P002":5.9763,"campaign_p013/P004":6.5852,
            "campaign_p013/P008":7.7781,"campaign_p023/P002":9.0096}
rows=[]; nfile=0
for st,x in stations.items():
    root = U+"mode6_rf/" if st=="campaign_p012/P001" else U+"data/"+st+"/F6_execute_E1/collection/capture/mode6_rf/"
    for f in sorted(glob.glob(root+"P*/capture/route_*/point_0001/attempt_01/tag_raw.rfb5")):
        d = re.search(r"mode6_rf/(P\d+)(_R2)?/", f); hd = 10*(int(d.group(1)[1:])-1); nfile+=1
        for obj, raw in frames(f):
            if obj.get('event')!='RESULT' or obj.get('role')!='tag' or not obj.get('ok'): continue
            pr = [e for e in obj.get('rx',[]) if e.get('cir_slot',-1)>=0 and e.get('received')]
            if len(pr)!=3 or obj.get('range_direct_m') is None or len(raw)<3*CB: continue
            txs = obj['aba_tx']; outp, midp = pr[0]['type'][0], pr[1]['type'][0]
            if pr[2]['type'][0]!=outp or midp==outp: continue
            r0,r1,r2 = [e['rx_hw'] for e in pr]
            frac = wrap(txs[1]-txs[0])/wrap(txs[2]-txs[0])
            d_mid = (wrap(r1-r0) - frac*wrap(r2-r0))*TICK
            P = {}
            Pout = 0
            for e in (pr[0], pr[2]):
                t = (np.arange(NS*UP)/UP - e['fp_index'])*TS
                Pout = Pout + 0.5*np.interp(tg, t, upmag2(cir(raw,e['cir_slot']))/e['rxpacc']**2)
            e = pr[1]; t = (np.arange(NS*UP)/UP - e['fp_index'])*TS + d_mid
            Pmid = np.interp(tg, t, upmag2(cir(raw,e['cir_slot']))/e['rxpacc']**2)
            P[outp], P[midp] = Pout, Pmid
            fp = {outp: np.mean([pr[0]['fp_dbm'],pr[2]['fp_dbm']]), midp: pr[1]['fp_dbm']}
            Ps = P['A']+P['B']
            rec = dict(st=st, x=x, hd=hd, out=outp, r_out=obj['range_direct_m'], d_mid=d_mid, fpA=fp['A'], fpB=fp['B'],
                       pkA=10*np.log10(P['A'][i_lo:i_hi].max())-113.77, pkB=10*np.log10(P['B'][i_lo:i_hi].max())-113.77)
            for name,PP in (("sum",Ps),("A",P['A']),("B",P['B'])):
                rec[f"T_{name}6"]=edge(PP,6); rec[f"T_{name}10"]=edge(PP,10); rec[f"T_{name}abs"]=edge_abs(PP)
            rows.append(rec)
df = pd.DataFrame(rows)
wd = os.environ.get("CS_WORKDIR",".")+"/.cache"; os.makedirs(wd, exist_ok=True); df.to_csv(wd+"/cir_sum_txn.csv", index=False)
print(nfile, len(df)); print(df.groupby("st").agg(n=("hd","size"), nh=("hd","nunique")).to_string())
print(df.describe().T[["count","mean","std","min","max"]].round(3).to_string())

