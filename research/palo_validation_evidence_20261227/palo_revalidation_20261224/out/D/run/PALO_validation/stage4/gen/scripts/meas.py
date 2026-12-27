"""0도 실측 거래 기록 -> out/meas_txn.csv (경로, txn, 포트별 보정 전 FP/RX, PRIMARY 보정 전력, s, 실패 원인, 거리).
세 경로 모두 원시 rfb5 캡처를 기존 recal.py 파서로 읽는다(읽기 전용, tar 는 풀지 않는다). 필터 입력 X 의 s, 거리와 대조한다.
포트 이름은 실측 A/B 다. 실측 s = (A-B)/(A+B) 이고 실측 A = HFSS LP-45 이므로 과제 표기 s=(P_B-P_A)/(P_B+P_A) 의 P_B(LP-45) 는 여기의 A 다."""
import sys, tarfile, hashlib
from pathlib import Path
import numpy as np, pandas as pd
V = Path(__file__).resolve().parents[3]; R = V.parent; G = V/'stage4/gen'
sys.dont_write_bytecode = True; sys.path[:0] = [str(V/'stage3/scripts'), str(R/'research/awpl_rxlevel_recal_mw_20261213')]
from recal import fp_recal, rfb5_results
import drive_recal as dr
from common import inputs, truth
TAR = R/'artifacts/F6_LEFT_SWEEP_SHADOW_20261127/pi_fafb13c7_06d_E_20261209/E12_lidar_rf_06i/s2_c707_20261210/r7_runs/runs_r30/r30_b_loop3_rf.tar'
def blobs(r):
    if r == 'Loop':
        assert hashlib.file_digest(TAR.open('rb'), 'sha256').hexdigest() == Path(str(TAR)+'.pisha').read_text().split()[0]
        with tarfile.open(TAR) as t:
            for m in sorted((m for m in t.getmembers() if m.name.startswith('RUNS/run_b_loop3_rf/F6_execute_E1/collection/capture/rf_stream/') and m.name.endswith('tag_raw.rfb5')), key=lambda m: m.mtime): yield t.extractfile(m).read()
    else:
        root, src = dr.RAW[dict(Zigzag='C2', B='B')[r]]
        for n, h in src.items(): b = dr.read_input(root/n); assert hashlib.sha256(b).hexdigest() == h, n; yield b
lin = lambda v: 10*np.log10(np.mean(10**(np.asarray(v, float)/10))) if len(v) else np.nan
if __name__ == '__main__':
    D = []
    for r in ('Loop', 'Zigzag', 'B'):
        ev = {e['txn']: e for b in blobs(r) for e in rfb5_results(b)}; L = []
        for k, e in sorted(ev.items()):
            d = dict(route=r, txn=k, ok=e.get('ok') is True, failure=e.get('failure') or '', begin_us=e['begin_us'], anchor_fp=e.get('anchor_fp_dbm'), range_raw=e.get('range_a_direct_m'))
            for p in 'AB':
                g = [x for x in e.get('rx', []) if x['type'][:1] == p and x.get('received') and x.get('fp_dbm_uncorrected') is not None]; q = [x for x in g if x.get('rx_dbm_uncorrected') is not None]; full = len(q) == len(g)
                f, l = ([x[c] for x in q] for c in ('fp_dbm_uncorrected', 'rx_dbm_uncorrected')); d[f'n_{p}'] = len(g); d[f'fp_{p}'] = lin(f); d[f'rl_{p}'] = lin(l); d[f'P_{p}'] = lin([fp_recal(a, b) for a, b in zip(f, l)]) if full else np.nan
            L.append(d)
        d = pd.DataFrame(L); z = inputs(r); X = z['X']; d = d.merge(pd.DataFrame(dict(txn=z['txn'], t=X[:, 0], s_in=X[:, 1], range_in=X[:, 2])), on='txn', how='outer'); a, b = 10**(d.P_A/10), 10**(d.P_B/10); d['s_P'] = (a-b)/(a+b)
        c = np.polyfit(d.begin_us[d.t.notna()], d.t[d.t.notna()], 1, full=False); d['t_all'] = np.where(d.t.notna(), d.t, np.polyval(c, d.begin_us)); w = z['win']; d['win'] = (d.t_all >= w[0]) & (d.t_all <= w[1])
        d['x'], d['y'], d['yaw'] = truth(r, d.t_all.values); k = d.t.notna(); u = (d.s_P-d.s_in)[k]
        print(r, '행', len(d), 'txn 번호 빈 곳', int(d.txn.max()-d.txn.min()+1-len(d)), '| 입력', k.sum(), 'ok', d.ok.sum(), '시계 직선 잔차 ms', np.abs(np.polyval(c, d.begin_us)-d.t)[k].max()*1e3, '| s 차 최대', u.abs().max(), '입력 s NaN', d.s_in[k].isna().sum())
        q = d[d.win]; print('  창 안', len(q), 'ok', q.ok.sum(), '실패', q[~q.ok].failure.value_counts().to_dict(), '창 안 txn 빈 곳', int(q.txn.max()-q.txn.min()+1-len(q)))
        print(q[q.ok][['fp_A', 'rl_A', 'P_A', 'fp_B', 'rl_B', 'P_B', 'anchor_fp']].quantile([0, .01, .05, .5, .95, 1]).round(1).to_string()); D.append(d)
    pd.concat(D).to_csv(G/'out/meas_txn.csv', index=False, float_format='%.10g')
