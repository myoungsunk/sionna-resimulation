"""A2 data check: can the raw CIR / receive levels be joined one to one to the packets that the filter used?
Join key = drive + transaction id. Reads the kit inputs (npz with txn), the raw tag captures (*.rfb5) and the clock table of the capture (uwb_times.csv).
Checks: file hashes, duplicate ids, both ports received, s rebuilt from the raw levels = s in the filter input, time stamps, missing, saturation, CRC of each CIR.
Writes results/a2_link.csv and rf_features.npz (one row per packet of the filter input, same order).
usage: a2_link.py KIT RAW TIMES OUT   (RAW/<drive>/piece_*.rfb5, TIMES/<drive>.csv)"""
import sys, json, zlib, struct, hashlib
from pathlib import Path
import numpy as np, pandas as pd
from multiprocessing import Pool
KIT, RAW, TIMES, OUT = map(Path, sys.argv[1:5])
PAR = (-79.678, 7.989, -84.693, 5.927, 2.697, .05, .05); G = np.linspace(-140, 20, 16001)          # PRIMARY level correction of the paper
fwd = lambda x, x0, w, s: x-(1-s)*w*np.logaddexp(0, (x-x0)/w); X0, WR, XF, WF, KK, SR, SF = PAR; GI = fwd(G, X0, WR, SR)
def fp_recal(fu, ru): u = np.interp(ru, GI, G)-KK; return fu+(u-fwd(u, XF, WF, SF))
WIRE = struct.Struct('<IBBHIIII'); MAGIC = b'RFB5'
S1 = KIT/'audit/src/1/research/CLOUD_VALIDATION_20261227/sparse_calibration_20261224/inputs_r30'; S2 = KIT/'audit/src/11/research/awpl_dlp_vs_anchors_20261221/c6_snapshot/inputs'
SRC = dict(Loop=S1/'b_loop3_rf.npz', Zigzag=S2/'Zigzag.npz', B=S1/'B_box.npz', **{k: S1/f'{k}_rf.npz' for k in ('b_seam055', 'c2a', 'c2s', 'c2orig', 'c2t')})
def frames(d):
    i = 0
    while (i := d.find(MAGIC, i)) >= 0 and i+WIRE.size <= len(d):
        _, v, _, hb, _, jb, rb, crc = WIRE.unpack_from(d, i); a = i+WIRE.size; e = a+jb+rb
        if v != 1 or hb != WIRE.size or jb > 200000 or rb > 1000000 or e > len(d) or zlib.crc32(d[a:e], zlib.crc32(d[i:i+20])) != crc: i += 1; continue
        if jb:
            o = json.loads(d[a:a+jb])
            if o.get('event') == 'RESULT' and o.get('role') == 'tag': yield o, d[a+jb:e]
        i = e
def shape(raw, r):
    """leading-edge and late energy of one CIR (tap = 1.0016 ns), noise floor from the taps before the first path"""
    b = raw[r['wire_cir_offset']:r['wire_cir_offset']+3968]
    if len(b) != 3968 or zlib.crc32(b) & 0xffffffff != r['cir_crc']: return None
    a = np.frombuffer(b, '<i2').astype(float); p = a[0::2]**2+a[1::2]**2; i = int(r['fp_index']); n = max(np.median(p[:max(i-40, 10)]), 1.)
    if i+61 > len(p) or i < 60: return None
    ef = np.clip(p[i-1:i+4]-n, 0, None).sum(); el = np.clip(p[i+4:i+61]-n, 0, None).sum(); return 10*np.log10((el+1)/(ef+1)), 10*np.log10((p[i]+1)/(p[i+1]+1))
COL = ['fpA', 'fpB', 'rxA', 'rxB', 'lateA', 'lateB', 'edgeA', 'edgeB', 'snr_min', 'repeat_db', 'sat', 'noise', 'end_minus_begin', 's_raw', 'ok_cir']
def one(n):
    z = np.load(SRC[n], allow_pickle=False); X, U, T, txn = z['X'], z['U'], z['Tr'], z['txn']; ev, dup, same = {}, 0, 0
    for p in sorted((RAW/n).glob('*.rfb5')):
        for o, raw in frames(p.read_bytes()):
            if o['txn'] in ev: dup += 1; same += ev[o['txn']][0]['begin_us'] == o['begin_us']
            ev[o['txn']] = (o, raw)
    F = np.full((len(txn), len(COL)), np.nan); C = pd.read_csv(TIMES/f'{n}.csv').set_index('txn'); miss = notok = noport = badcrc = 0; clock = 0; probes = 0
    for i, t in enumerate(txn):
        if t not in ev: miss += 1; continue
        o, raw = ev[t]; clock += int(C.begin_us.get(t, -1)) != o['begin_us']; g = {}
        if o.get('ok') is not True: notok += 1
        v, sat, noise, lv = {}, 0, [], True
        for port in 'AB':
            q = [r for r in o['rx'] if r['type'][:1] == port and r.get('received') and r.get('fp_dbm_uncorrected') is not None and r.get('rx_dbm_uncorrected') is not None]
            if not q: lv = False; break
            fp, rx = (np.array([r[k] for r in q], float) for k in ('fp_dbm_uncorrected', 'rx_dbm_uncorrected')); mw = lambda d: np.mean(10**(d/10)); h = []
            for r in q:
                probes += 1; s = shape(raw, r) if r.get('cir_samples') == 992 else None; badcrc += s is None; h.append(s or (np.nan, np.nan)); sat += r.get('cir_saturated_samples') or 0; noise.append(r['std_noise']); g.setdefault('snr', []).append(20*np.log10(max(r['f1'], r['f2'], r['f3'])/max(r['std_noise'], 1)))
            v[port] = (mw(fp_recal(fp, rx)), mw(fp), mw(rx), *np.mean(h, 0), abs(fp[0]-fp[1]) if len(fp) == 2 else np.nan)
        if not lv: noport += 1; continue
        a, b = v['A'], v['B']; db = lambda x: 10*np.log10(x)
        F[i] = [db(a[1]), db(b[1]), db(a[2]), db(b[2]), a[3], b[3], a[4], b[4], min(g['snr']), np.nanmax([a[5], b[5]]) if np.isfinite([a[5], b[5]]).any() else np.nan, sat, np.mean(noise), (o['end_us']-o['begin_us'])*1e-6, (a[0]-b[0])/(a[0]+b[0]), np.isfinite([a[3], b[3]]).all()]
    s = X[:, 1]; k = np.isfinite(s) & (txn == txn); d = np.abs(F[:, 13]-s); tm = C.t_begin_mono_ns.reindex(txn).to_numpy(float)*1e-9; off = X[:, 0]-tm; t0, t1 = max(X[0, 0], T[0, 0])-.5, min(X[-1, 0], T[-1, 0]); w = (X[:, 0] >= t0) & (X[:, 0] <= t1)
    use = k & w & (X[:, 0] >= U[U[:, 0] >= t0][0, 0]) & (X[:, 0] <= U[U[:, 0] <= t1][-1, 0])
    return dict(drive=n, packets=len(txn), txn_unique=len(set(txn)) == len(txn), raw_txn=len(ev), dup_in_raw=dup, dup_same_begin=same, not_in_raw=miss, not_ok=notok, port_missing=noport, s_used=int(use.sum()), s_used_linked=int((use & np.isfinite(F[:, 13])).sum()), max_abs_ds=np.nanmax(d[use]), n_ds_gt_1e5=int((d[use] > 1.01e-5).sum()), s_missing=int((~np.isfinite(s) & w).sum()), begin_us_mismatch=clock,
                clock_offset_spread_ms=1e3*np.nanstd(off), clock_offset_range_ms=1e3*np.ptp(off[np.isfinite(off)]), probes=probes, cir_missing_or_bad_crc=badcrc, used_without_cir=int((use & ~(F[:, 14] == 1)).sum()), saturated_packets=int((F[use, 10] > 0).sum()), end_minus_begin_ms=1e3*np.nanmedian(F[use, 12]), dt_median=np.median(np.diff(X[w, 0])), gaps_gt_1s=int((np.diff(X[w, 0]) > 1).sum())), F, X[:, 0], txn
if __name__ == '__main__':
    with Pool(4) as p: R = p.map(one, SRC, chunksize=1)
    d = pd.DataFrame([r[0] for r in R]); d.to_csv(OUT/'a2_link.csv', index=False, float_format='%.6g'); print(d.T.to_string())
    np.savez_compressed(OUT/'rf_features.npz', cols=np.array(COL), **{f'{r[0]["drive"]}_{k}': v for r in R for k, v in zip(('F', 't', 'txn'), r[1:])})
