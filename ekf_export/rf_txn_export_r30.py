# R30 런 6개용: R13의 rf_extract.py(라이다 보간 위치) + rf_txn_export.py를 값만 바꿔 합친 사본. 계산식은 그대로.
# 사용: python rf_txn_export_r30.py <이 저장소의 R30 폴더(런 폴더·labpc/가 있는 곳)>
import sys, csv, json, math, os, glob, bisect
from rfb5 import records
LP = lambda p: p
R = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
SESS = {}
for b in sorted(glob.glob(R+'/labpc/serial_*.bin')):
    for o, _ in records(b):
        if o.get('event') == 'RESULT' and o.get('session') is not None: SESS.setdefault(o['session'], b); break
def points(name, cap, tags):   # = FLOOR_TILE_MAP_20261211/rf_extract.py run()
    est = [(r['scan_t'], r['fit']) for r in map(json.loads, open(cap+'/lidar_estimate.jsonl')) if r.get('kind') == 'scan' and r.get('fit') and not r.get('error')]
    ts = [e[0] for e in est]
    tm = {int(r['txn']): int(r['t_begin_mono_ns'])/1e9 for r in csv.DictReader(open(cap+'/rf_stream/route_001/uwb_times.csv'))}
    out = {}
    for f in tags:
        for o, _ in records(f):
            if o.get('event') != 'RESULT' or o.get('role') != 'tag': continue
            p = {'A': [], 'B': []}
            for x in o.get('rx', []):
                t = x.get('type', '')
                if t[:1] in p and x.get('received') and x.get('rx_dbm') is not None: p[t[:1]].append(x['rx_dbm'])
            out[o['txn']] = (o.get('ok'), o.get('failure'), o.get('pair_leg'), p)
    rows = []
    for txn in sorted(out):
        ok, fail, leg, p = out[txn]; t = tm.get(txn)
        if t is None: continue
        i = bisect.bisect(ts, t); j = min(max(i, 1), len(ts)-1)
        (t0, a), (t1, b) = est[j-1], est[j]; w = min(max((t-t0)/(t1-t0), 0), 1) if t1 > t0 else 0
        gap = min(abs(t-t0), abs(t-t1))
        rows.append([txn, round(t, 3), round(a[0]+w*(b[0]-a[0]), 4), round(a[1]+w*(b[1]-a[1]), 4), round(gap, 3), int(bool(ok)), fail or '', leg,
                     int(bool(p['A'])), int(bool(p['B'])), round(sum(p['A'])/len(p['A']), 2) if p['A'] else '', round(sum(p['B'])/len(p['B']), 2) if p['B'] else ''])
    f = HERE+'/rf_points_%s.csv' % name
    with open(f, 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow('txn t_mono x y fit_gap_s ok failure pair_leg A_rx B_rx A_dbm B_dbm'.split()); w.writerows(rows)
    print(name, 'points', len(rows), 'max fit gap s', max(r[4] for r in rows))
    return f
db = lambda mw: round(10*math.log10(sum(mw)/len(mw)), 3) if mw else ''
RUNS = []
for d in sorted(glob.glob(R+'/*_rf')):
    name = os.path.basename(d); rs = d+'/collection/capture/rf_stream'
    tags = sorted(os.path.relpath(p, rs).replace(chr(92), '/') for p in glob.glob(rs+'/**/tag_raw.rfb5', recursive=True))
    session = int(glob.glob(rs+'/route_001/route_*')[0].rsplit('_', 1)[1])
    RUNS.append((name, rs, tags, SESS[session], session, points(name, d+'/collection/capture', [rs+'/'+t for t in tags])))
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
