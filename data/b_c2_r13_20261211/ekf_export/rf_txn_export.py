# txn별 포트 A/B 첫 경로 전력(fp_dbm)과 거리. Tag: tag_raw.rfb5, Anchor: Lab PC serial .bin (같은 RFB5 틀).
# s 정의는 station sweep(PAPER1 cell 10)과 같게: 탐침(POLL 제외)의 fp_dbm → mW, txn 안에서 포트별 평균, s=(A-B)/(A+B).
# 사용: python rf_txn_export.py <runs_r13>
import sys, csv, json, math, os
from rfb5 import records
LP = lambda p: chr(92)*2 + '?' + chr(92) + os.path.abspath(p)
R = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = [('B', R+'/full/run_b_loop3/F6_execute_E1/collection/capture/rf_stream', ['route_001/route_207603670/point_0001/attempt_01/tag_raw.rfb5', 'route_001.piece_0002/tag_raw.rfb5'], R+'/labpc/serial_20261210T171518Z.bin', 207603670, HERE+'/../FLOOR_TILE_MAP_20261211/rf_points_B.csv'),
        ('C2', R+'/c2/run_c2_zigzag3/F6_execute_E1/collection/capture/rf_stream', ['route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5'], R+'/labpc/serial_20261210T175121Z.bin', 1489517081, HERE+'/../FLOOR_TILE_MAP_20261211/rf_points_C2.csv')]
db = lambda mw: round(10*math.log10(sum(mw)/len(mw)), 3) if mw else ''
for name, rs, tags, binf, session, pts in RUNS:
    tm = {int(r['txn']): r for r in csv.DictReader(open(LP(rs+'/route_001/uwb_times.csv')))}
    xy = {int(r['txn']): r for r in csv.DictReader(open(pts))}
    anc = {o['txn']: o for o, _ in records(LP(binf)) if o.get('event') == 'RESULT' and o.get('session') == session}
    tag = {}
    for t in tags:
        for o, _ in records(LP(rs+'/'+t)):
            if o.get('event') == 'RESULT' and o.get('role') == 'tag': tag[o['txn']] = o
    cols = ('txn ok failure pair_leg probe_sequence begin_us t_begin_mono_ns t_begin_wall_ns n_A n_B fp_A_dbm fp_B_dbm fp_A_dbm_uncorrected fp_B_dbm_uncorrected rx_A_dbm rx_B_dbm '
            's D_db P_dbm poll_fp_dbm range_direct_m range_direct_ci3_m range_a_direct_m range_b_direct_m range_ci_inst_m range_ci3_m anchor_fp_dbm anchor_rx_dbm '
            'anchor_ok anchor_failure anchor_range_direct_m x_m y_m fit_gap_s').split()
    rows = []
    for txn in sorted(set(tag) | set(anc)):
        o = tag.get(txn, {}); a = anc.get(txn, {}); t = tm.get(txn, {}); p = xy.get(txn, {})
        P = {k: {'A': [], 'B': []} for k in ('fp_dbm', 'fp_dbm_uncorrected', 'rx_dbm')}; poll = ''
        for x in o.get('rx', []):
            ty = x.get('type', '')
            if ty == 'POLL': poll = x.get('fp_dbm', '')
            elif ty[:1] in 'AB' and x.get('received'):
                for k in P:
                    if x.get(k) is not None: P[k][ty[:1]].append(10**(x[k]/10))
        A, B = P['fp_dbm']['A'], P['fp_dbm']['B']; s = D = Pm = ''
        if A and B:
            ma, mb = sum(A)/len(A), sum(B)/len(B); s = round((ma-mb)/(ma+mb), 5); D = round(10*math.log10(ma/mb), 3); Pm = round(10*math.log10((ma+mb)/2), 3)
        g = lambda d, k: '' if d.get(k) is None else d.get(k)
        rows.append([txn, g(o, 'ok'), g(o, 'failure'), g(o, 'pair_leg'), g(o, 'probe_sequence'), g(o, 'begin_us'), t.get('t_begin_mono_ns', ''), t.get('t_begin_wall_ns', ''), len(A), len(B),
                     db(A), db(B), db(P['fp_dbm_uncorrected']['A']), db(P['fp_dbm_uncorrected']['B']), db(P['rx_dbm']['A']), db(P['rx_dbm']['B']), s, D, Pm, poll,
                     g(o, 'range_direct_m'), g(o, 'range_direct_ci3_m'), g(o, 'range_a_direct_m'), g(o, 'range_b_direct_m'), g(o, 'range_ci_inst_m'), g(o, 'range_ci3_m'), g(o, 'anchor_fp_dbm'), g(o, 'anchor_rx_dbm'),
                     g(a, 'ok'), g(a, 'failure'), g(a, 'range_direct_m'), p.get('x', ''), p.get('y', ''), p.get('fit_gap_s', '')])
    with open(HERE+'/rf_txn_%s.csv' % name, 'w', newline='') as f: w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    both = [r for r in rows if r[16] != '']; ss = sorted(r[16] for r in both); rg = [r[20] for r in rows if r[20] != '']
    print(name, 'txn rows', len(rows), 'tag', len(tag), 'anchor', len(anc), 'both ports', len(both), 's min/med/max', ss[0], ss[len(ss)//2], ss[-1], 'range n', len(rg), 'min/max', round(min(rg), 2), round(max(rg), 2),
          'tag range == anchor range:', sum(1 for r in rows if r[20] != '' and r[30] != '' and abs(r[20]-r[30]) < 1e-9), '/', sum(1 for r in rows if r[20] != '' and r[30] != ''))
    types = {}
    for o in tag.values():
        k = (o.get('probe_sequence'), tuple((x.get('type'), x.get('ctrl')) for x in o.get('rx', []))); types[k] = types.get(k, 0)+1
    print('  rx 구성(type, ctrl) 빈도 상위:', sorted(types.items(), key=lambda q: -q[1])[:4])
