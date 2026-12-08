# cell 20 | run run_wtr3yad6snpya4hgk178ztvp6v | status succeeded | admitted 2026-12-07T09:33:18.270Z
# nadir 3개 heading에서 A/B 포트 CIR을 공통 시간축으로 정렬하고 수치 요약
# group: CIR 디코딩과 두 포트 CIR overlay (nadir)
# NOTE: exported verbatim from the session notebook. Input paths are the session container's staging paths; see README_KO.md.

import struct, zlib, json, os, numpy as np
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
NS, CB = 992, 3968
TS = 1e9/(2*499.2e6)          # ns per CIR sample
TICK = 1e9/(128*499.2e6)      # ns per DW tick
M40 = 1<<40
def wrap(d): return ((d + M40//2) % M40) - M40//2
def cir(raw, slot):
    a = np.frombuffer(raw[slot*CB:(slot+1)*CB], dtype='<i2').astype(float).reshape(-1,2)
    return a[:,0] + 1j*a[:,1]
UP = 16
def upmag(h):
    H = np.fft.fft(h); n = len(h)
    Z = np.zeros(n*UP, complex); Z[:n//2] = H[:n//2]; Z[-n//2:] = H[-n//2:]
    return np.abs(np.fft.ifft(Z))*UP
base="/mnt/user-data/uploads/mode6_rf/"
files = {0:"P001/capture/route_402790574", 40:"P005/capture/route_3749137655", 90:"P010/capture/route_27450146"}
tg = np.arange(-8, 30.0001, 0.05)
res = {}
for hd, sub in files.items():
    fr = frames(base+sub+"/point_0001/attempt_01/tag_raw.rfb5")
    rows = []
    for obj, raw in fr:
        if obj.get('event')!='RESULT' or obj.get('role')!='tag' or not obj.get('ok'): continue
        pr = [e for e in obj['rx'] if e.get('cir_slot',-1)>=0 and e.get('received')]
        if len(pr)!=3: continue
        txs = obj['aba_tx']; types=[e['type'] for e in pr]
        # outer two probes share a port; middle is the other port
        out_port = types[0][0]; mid_port = types[1][0]
        r0, r1, r2 = [e['rx_hw'] for e in pr]
        # arrival of middle probe relative to interpolated outer-port arrival (ns)
        frac = wrap(txs[1]-txs[0])/wrap(txs[2]-txs[0])
        d_mid = (wrap(r1-r0) - frac*wrap(r2-r0))*TICK        # mid minus outer
        d_BA = d_mid if mid_port=='B' else -d_mid
        rows.append(dict(types=types, pr=pr, raw=raw, out=out_port, mid=mid_port, dBA=d_BA, obj=obj))
    fpA = np.median([e['fp_dbm'] for r in rows for e in r['pr'] if e['type'][0]=='A'])
    fpB = np.median([e['fp_dbm'] for r in rows for e in r['pr'] if e['type'][0]=='B'])
    strong = 'A' if fpA>=fpB else 'B'
    acc = {'A':[], 'B':[]}; fpt = {'A':[], 'B':[]}
    for r in rows:
        for e in r['pr']:
            port = e['type'][0]
            # time zero = strong port's LDE first path of this transaction
            off = 0.0 if port==strong else (r['dBA'] if port=='B' else -r['dBA'])
            m = upmag(cir(r['raw'], e['cir_slot']))/e['rxpacc']
            t = (np.arange(NS*UP)/UP - e['fp_index'])*TS + off
            acc[port].append(np.interp(tg, t, m)**2); fpt[port].append(off)
    P = {p: np.array(acc[p]) for p in acc}
    dBA = np.array([r['dBA'] for r in rows])
    res[hd] = dict(P=P, dBA=dBA, strong=strong, fpA=fpA, fpB=fpB, n=len(rows), fpt=fpt,
                   legs=[r['out']+r['mid']+r['out'] for r in rows])
    print(f"\nheading {hd} deg: txns {len(rows)}, legs {dict(zip(*np.unique(res[hd]['legs'],return_counts=True)))}, strong={strong}, fp_dbm A {fpA:.1f} B {fpB:.1f}")
    print(f"  LDE-based B-A arrival: median {np.median(dBA):+.3f} ns ({np.median(dBA)*0.2998:+.3f} m), MAD {np.median(np.abs(dBA-np.median(dBA))):.3f} ns")
    for p in 'AB':
        mp = P[p].mean(0); db = 10*np.log10(mp) - 113.77
        ipk = np.argmax(mp[(tg>-4)&(tg<8)]) + np.searchsorted(tg,-4)
        # leading edge: first time the mean profile reaches -6 dB and -10 dB of its own peak (within -6..pk)
        seg = slice(np.searchsorted(tg,-6), ipk+1)
        def cross(level):
            x = db[seg] - (db[ipk]-level); j = np.argmax(x>=0); 
            return tg[seg][j]
        noise = 10*np.log10(np.median(mp[tg<-5])) - 113.77
        # per-transaction leading-edge (-6 dB of own peak) time
        le=[]
        for row in P[p]:
            j = np.argmax(row[(tg>-4)&(tg<8)]) + np.searchsorted(tg,-4)
            s2 = slice(np.searchsorted(tg,-6), j+1); x = row[s2] >= row[j]*10**(-0.6)
            le.append(tg[s2][np.argmax(x)])
        le=np.array(le)
        print(f"  port {p}: n {len(P[p])}, peak {db[ipk]:.1f} dBm at {tg[ipk]:+.2f} ns, noise floor {noise:.1f} dBm, -6dB edge {cross(6):+.2f} ns, -10dB edge {cross(10):+.2f} ns, LDE mark median {np.median(fpt[p]):+.2f} ns; per-txn -6dB edge median {np.median(le):+.2f} sd {le.std():.2f}")
os.makedirs(os.environ.get("CS_WORKDIR",".")+"/.cache", exist_ok=True)
np.savez(os.environ.get("CS_WORKDIR",".")+"/.cache/cir_overlay.npz", tg=tg,
         **{f"P{p}_{hd}": res[hd]['P'][p] for hd in res for p in 'AB'},
         **{f"dBA_{hd}": res[hd]['dBA'] for hd in res})

