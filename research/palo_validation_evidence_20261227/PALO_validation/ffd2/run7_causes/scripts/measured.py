"""후보 1. 실측 s 를 원시 rfb5 의 수신별 전력에서 정의별로 다시 만든다. 8개 주행 + Loop. -> out/measured.csv, out/measured_check.csv
s = (A-B)/(A+B), A·B = 포트별 수신(1~2회)의 mW 평균. 정의마다 수신별 FP 보정만 다르다."""
import sys, json, hashlib
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]; V = R.parents[1]; REPO = V.parent; sys.dont_write_bytecode = True
sys.path[:0] = [str(V/'stage4/gen/scripts'), str(V/'stage3/scripts'), str(REPO/'research/awpl_rxlevel_recal_mw_20261213')]
import recal, drive_recal as dr, meas
DEF = dict(uncorr=lambda f, l: f, current=lambda f, l: recal.fp_current(f), primary=lambda f, l: recal.fp_recal(f, l), sens=lambda f, l: recal.fp_recal(f, l, 'SENS'))
def blobs(r):
    if r in ('B', 'C2', 'Loop'): yield from meas.blobs({'C2': 'Zigzag'}.get(r, r)); return
    rep = json.loads((REPO/'meas_ffd_ekf_results/phase2_short_cache/short_routes_export_report.json').read_text(encoding='utf8'))['runs'][r]['input_sha256']; rep = rep if isinstance(rep, dict) else __import__('ast').literal_eval(rep)
    k, = [k for k in rep if k.endswith('tag_raw.rfb5')]; b = dr.read_input(REPO/'data/short_routes_20261211'/k.replace('\\', '/')); assert hashlib.sha256(b).hexdigest() == rep[k]; yield b
if __name__ == '__main__':
    L = []; mw = lambda v: float(np.mean(10**(np.asarray(v, float)/10)))
    for r in ('B', 'C2', 'A1_R19B', 'A2_R19B', 'A2_R20', 'C2S_R20', 'S1_R18', 'S2_R18', 'Loop'):
        ev = {e['txn']: e for b in blobs(r) for e in recal.rfb5_results(b)}
        for t, e in sorted(ev.items()):
            g = {p: [(x['fp_dbm_uncorrected'], x.get('rx_dbm_uncorrected')) for x in e.get('rx', []) if x['type'][:1] == p and x.get('received') and x.get('fp_dbm_uncorrected') is not None] for p in 'AB'}
            if not all(g.values()): continue
            full = all(l is not None for v in g.values() for _, l in v); d = dict(run=r, txn=t, n_A=len(g['A']), n_B=len(g['B']))
            for p in 'AB': d[f'fp_{p}'] = 10*np.log10(mw([f for f, _ in g[p]])); d[f'rx_{p}'] = 10*np.log10(mw([l for _, l in g[p]])) if full else np.nan
            for n, f in DEF.items():
                if n in ('primary', 'sens') and not full: d[f's_{n}'] = np.nan; continue
                a, b = (mw([float(f(np.float64(u), l)) for u, l in g[p]]) for p in 'AB'); d[f's_{n}'] = (a-b)/(a+b); d[f'P_{n}'] = 10*np.log10((a+b)/2)
            L.append(d)
        print(r, len(ev), flush=True)
    M = pd.DataFrame(L); M.to_csv(R/'out/measured.csv', index=False, float_format='%.9g')
    P = pd.read_csv(V/'ffd2/run6_p6/out/p6_four.csv')[['run', 'txn', 's6', 'dx']].merge(M, on=['run', 'txn'], how='left', validate='1:1'); S = pd.read_csv(V/'ffd2/run4/out/resid_slots.csv.gz')[['route', 'txn', 's_meas']].dropna(); S['run'] = S.route.replace('Zigzag', 'C2'); S = S.merge(M, on=['run', 'txn'], how='left')
    C = [dict(check='P6 s6 와 CURRENT 재계산', n=len(P), n_nan=int(P.s_current.isna().sum()), max=(P.s6-P.s_current).abs().max(), rms=np.sqrt(((P.s6-P.s_current)**2).mean()))]+[dict(check=f'{r}: s_meas 와 PRIMARY 재계산', n=len(g), n_nan=int(g.s_primary.isna().sum()), max=(g.s_meas-g.s_primary).abs().max(), rms=np.sqrt(((g.s_meas-g.s_primary)**2).mean())) for r, g in S.groupby('run')]
    lo = P[(P.fp_A <= -88.5) & (P.fp_B <= -88.5)]; hi = P.drop(lo.index); C += [dict(check=f'CURRENT 와 PRIMARY 의 차, {k}', n=len(g), n_nan=int(g.s_primary.isna().sum()), max=(g.s_current-g.s_primary).abs().max(), rms=np.sqrt(((g.s_current-g.s_primary)**2).mean())) for k, g in (('두 포트 모두 -88.5 dBm 이하', lo), ('한 포트라도 그 위', hi))]
    C = pd.DataFrame(C); C.to_csv(R/'out/measured_check.csv', index=False, float_format='%.4g'); print(C.to_string())
