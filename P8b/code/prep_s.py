"""6개 짧은 주행의 거래별 PRIMARY s를 원시 tag_raw.rfb5에서 기존 함수로 계산한다. 같은 함수의 CURRENT s가 export s와 1e-6 안에서 같아야 통과.
저장소 루트에서 실행: python -B research/pol_heading_causal_20261221/P8b/code/prep_s.py"""
import hashlib, json, math, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, 'research/awpl_rxlevel_recal_mw_20261213')
from recal import rfb5_results
from drive_recal import probe_ports, mw_s, read_input
S = Path('meas_ffd_ekf_results/phase2_short_cache'); RAW = Path('data/short_routes_20261211'); O = Path('research/pol_heading_causal_20261221/P8b/results')
REP = json.loads((S/'short_routes_export_report.json').read_text(encoding='utf8'))['runs']
gate = []
for run in ('A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18'):
    ins = REP[run]['input_sha256']; ins = ins if isinstance(ins, dict) else eval(ins)
    keys = [k for k in ins if k.endswith('tag_raw.rfb5')]; assert len(keys) == 1, keys
    p = RAW/keys[0].replace('\\', '/'); raw = read_input(p); assert hashlib.sha256(raw).hexdigest() == ins[keys[0]], run
    ev = {}
    for e in rfb5_results(raw): ev[e['txn']] = e
    rf = pd.read_csv(S/run/f'rf_txn_{run}.csv', float_precision='round_trip')
    rows, diff, miss_ref, miss_rx = [], [], 0, 0
    for r in rf.itertuples():
        e = ev.get(int(r.txn), {}); ports = probe_ports(e) if e else None
        cur = mw_s(ports, 'CURRENT') if ports else None
        if np.isfinite(r.s) and cur is not None: diff.append(abs(cur-r.s))
        elif np.isfinite(r.s) != (cur is not None): miss_ref += 1
        ok = bool(r.ok) and ports is not None
        if ok and any(rx.get('rx_dbm_uncorrected') is None or not math.isfinite(rx['rx_dbm_uncorrected']) for v in ports.values() for rx in v): ok = False; miss_rx += 1
        rows.append(dict(txn=int(r.txn), s_export=r.s, s_CURRENT=mw_s(ports, 'CURRENT') if ok else np.nan, s_PRIMARY=mw_s(ports, 'PRIMARY') if ok else np.nan, s_common_valid=ok))
    d = pd.DataFrame(rows); d.to_csv(O/f's_recal_{run}.csv', index=False)
    g = dict(run=run, raw=str(p), raw_sha256=ins[keys[0]], n_rows=len(rf), n_events=len(ev), compared=len(diff), max_abs_diff=max(diff) if diff else np.nan, n_ge_1e6=int(sum(x >= 1e-6 for x in diff)), missing_ref=miss_ref, missing_rx=miss_rx, n_primary=int(d.s_PRIMARY.notna().sum()), rms_primary_minus_current=float(np.sqrt(np.nanmean((d.s_PRIMARY-d.s_export)**2))))
    g['gate'] = 'PASS' if g['n_ge_1e6'] == 0 and miss_ref == 0 and len(diff) > 0 else 'FAIL'; gate.append(g); print(g)
pd.DataFrame(gate).to_csv(O/'s_recal_gate.csv', index=False)
