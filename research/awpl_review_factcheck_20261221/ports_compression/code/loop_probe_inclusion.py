"""Per-probe uncorrected RX for R30 b_loop3 from raw tag_raw.rfb5 (CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip),
restricted to the C6 Loop evaluation window; inclusion in the bench RX range. Parser = recal.rfb5_results (copied)."""
import io, json, struct, sys, zipfile, zlib, numpy as np, pandas as pd
R = "/home/user/sionna-resimulation/research/"; RAW, OUT = sys.argv[1], sys.argv[2]
WIRE = struct.Struct("<IBBHIIII"); MAGIC = b"RFB5"
def rfb5_results(data):
    offset = 0
    while (offset := data.find(MAGIC, offset)) >= 0 and offset + WIRE.size <= len(data):
        _, version, _, header_len, _, json_len, raw_len, crc = WIRE.unpack_from(data, offset)
        body = offset + WIRE.size; end = body + json_len + raw_len
        if (version != 1 or header_len != WIRE.size or json_len > 200_000 or raw_len > 1_000_000 or end > len(data)): offset += 1; continue
        if zlib.crc32(data[body:end], zlib.crc32(data[offset:offset + 20])) != crc: offset += 1; continue
        if json_len:
            ev = json.loads(data[body:body + json_len])
            if ev.get("event") == "RESULT" and ev.get("role") == "tag": yield ev
        offset = end
b = json.load(open(OUT + "/bench/bench_summary.json")); lo, hi = b["rx_raw_min"], b["rx_raw_max"]
z = zipfile.ZipFile(RAW); names = sorted(n for n in z.namelist() if n.startswith("R30_drive/r30_b_loop3_rf/") and n.endswith("tag_raw.rfb5"))
order = [n for n in names if "/route_001/" in n] + [n for n in names if "/route_001/" not in n]
events = {}
for n in order:
    for ev in rfb5_results(z.read(n)): events[ev["txn"]] = ev
c = np.load(R + "awpl_c6_range_error_20261217/inputs/Loop.npz"); X, txn, w = c["X"], c["txn"], c["win"]
m = (X[:, 0] >= w[0]) & (X[:, 0] <= w[1]) & np.isfinite(X[:, 1]); T = txn[m]
rows = []; missing = 0
for t in T:
    ev = events.get(int(t))
    if ev is None: missing += 1; continue
    for rx in ev.get("rx", []):
        p = rx["type"][:1]
        if p in "AB" and rx.get("received") and rx.get("fp_dbm") is not None:
            rows.append(dict(txn=int(t), port=p, ctrl=rx.get("ctrl"), rx_unc=rx.get("rx_dbm_uncorrected"), rx_cor=rx.get("rx_dbm"), fp_unc=rx.get("fp_dbm_uncorrected")))
P = pd.DataFrame(rows); P.to_csv(OUT + "/loop_window_probes.csv", index=False)
v = P.rx_unc.astype(float); ok = np.isfinite(v); ins = (v >= lo) & (v <= hi)
L = pd.read_csv(R + "cir_ekf_v5_v6_20261215/work/r30/r30_b_loop3__extract-2/rf_txn_r30_b_loop3_v5.csv").set_index("txn")
g = P.groupby(["txn", "port"]); mu = g.rx_cor.mean().unstack(); mu_u = g.rx_unc.mean().unstack()
res = {"txn_in_window_valid_s": int(m.sum()), "txn_missing_in_raw": missing, "n_probes": int(ok.sum()),
       "per_probe_inside": int(ins[ok].sum()), "per_probe_pct": round(100 * ins[ok].mean(), 3), "rx_unc_min": float(v.min()), "rx_unc_max": float(v.max()),
       "max|portmean(rx_dbm corrected)-csv rx_A_dbm|": float(np.nanmax(np.abs(mu.A.values - L.loc[mu.index].rx_A_dbm.values))),
       "max|portmean(rx_dbm corrected)-csv rx_B_dbm|": float(np.nanmax(np.abs(mu.B.values - L.loc[mu.index].rx_B_dbm.values))),
       "ctrl_by_port": {p: P[P.port == p].ctrl.value_counts().to_dict() for p in "AB"}}
vu = np.r_[mu_u.A.values, mu_u.B.values]; vu = vu[np.isfinite(vu)]
res["port_avg_uncorrected_pct"] = round(100 * ((vu >= lo) & (vu <= hi)).mean(), 3)
json.dump(res, open(OUT + "/loop_probe_inclusion.json", "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
