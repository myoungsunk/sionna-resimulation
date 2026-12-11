# Tag RESULT → txn별 성공 여부와 수신 세기(rx_dbm). 위치는 라이다 맞춤을 시간으로 보간. 읽기 전용.
import sys, json, csv, glob, bisect, os
LP = lambda p: chr(92)*2 + '?' + chr(92) + os.path.abspath(p)  # Windows long path
sys.path.insert(0, 'FLOOR_TILE_MAP_20261211'); from rfb5 import records
def run(name, cap, times=None, tags=None):
    est = [(r['scan_t'], r['fit']) for r in map(json.loads, open(cap+'/lidar_estimate.jsonl')) if r.get('kind') == 'scan' and r.get('fit') and not r.get('error')]
    ts = [e[0] for e in est]
    tm = {}
    for f in times or glob.glob(cap+'/rf_stream/route_*/uwb_times.csv'):
        for r in csv.DictReader(open(LP(f))): tm[int(r['txn'])] = int(r['t_begin_mono_ns'])/1e9
    out = {}
    for f in tags or sorted(glob.glob(cap+'/rf_stream/**/tag_raw.rfb5', recursive=True)):
        for o, _ in records(LP(f)):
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
    with open('FLOOR_TILE_MAP_20261211/rf_points_%s.csv' % name, 'w', newline='') as f:
        w = csv.writer(f); w.writerow('txn t_mono x y fit_gap_s ok failure pair_leg A_rx B_rx A_dbm B_dbm'.split()); w.writerows(rows)
    n = len(rows); print(name, 'tag results', len(out), 'with time', n, 'ok', sum(r[5] for r in rows), 'A_rx', sum(r[8] for r in rows), 'B_rx', sum(r[9] for r in rows), 'BOTH', sum(r[8] and r[9] for r in rows), 'max fit gap s', max(r[4] for r in rows))
    import collections; print(collections.Counter(r[6] for r in rows if not r[5]))
run('B', 'RECOVERY_B_R13_20261211/capture'); c = sys.argv[1]; run('C2', c, [c+'/rf_stream/route_001/uwb_times.csv'], [c+'/rf_stream/route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5'])
