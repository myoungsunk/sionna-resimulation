"""May a 0 deg drive be scored? Decided from the times and the logs alone, BEFORE any heading error exists (RULES_0deg_drives_FROZEN_20261228.md).
Answer: 통과, 제외 or 사람이 확인. score1s.py `one` scores only on 통과.
제외 only for the reasons of the frozen rules: driven before they were frozen, not completed, clock check failed, gap in the reference.
Anything else that is odd, and anything that cannot be judged because a log is missing, is 사람이 확인, never 통과.

Limits, all older than the frozen rules and none chosen here:
  reference gap > .5 s                 policy kit of 24 Dec, policy_replay.py lines 40, 88 and 131; policy plan of 24 Dec ("0.5초 초과 기준 공백")
  reference not covering an edge       policy_replay.py line 39 (review, at any length); a missing edge > .5 s is treated as a gap here
  IMU gap > .2 s                       policy_replay.py line 40 (review)
  state older than 1 s                 policy plan of 24 Dec ("1초보다 오래된 경우")
  range outside .5 to 15 m             frozen rules; policy_replay.py line 41 (review)
  clock line error, wall step > 5 ms   clock_sync.py of the drive kit (LINE_ERROR_MAX_NS, no_wall_step_gt_5ms)
The frozen rules say "기준 궤적 공백" without a length; .5 s is used here until MSK decides whether to write it there.

The whole time axis from the first to the last RF record is checked, not only the 1 s grid points: a gap counts with its full length if any part of it lies in
the drive, a row with a missing value is a missing row, and the stretch before the first or after the last reference counts too.
usage: eligibility.py <drive.npz> <run folder or log.json>       (npz: U [t, step, gyro], X [t, s, range], Tr [t, x, y, unwrapped yaw])
A log.json may hold confirmed: {item: {by, reason}}. It clears a 사람이 확인 that only needs a look (range, IMU gap, short edge), never 제외 or missing evidence."""
import sys, json, math
from datetime import datetime
from pathlib import Path
import numpy as np
PASS, OUT, ASK = '통과', '제외', '사람이 확인'; REF, DONE, CLOCK, DATE, RANGE, STATE = '기준 궤적', '완주', '시계', '기준 고정 뒤 주행', '거리', '운동 상태'
FREEZE = datetime.fromisoformat('2026-12-28T19:16:30+09:00'); REF_GAP, IMU_GAP, STATE_AGE, RMIN, RMAX, CLOCK_NS = .5, .2, 1., .5, 15., 5_000_000
EPS = 1e-6  # times are floats of ~1e4 s; a gap of exactly the limit is not over it
def f(item, status, detail, look=False): return dict(item=item, status=status, detail=detail, look=look)   # look: a person may clear it after looking
def bad_times(t): return None if np.isfinite(t).all() and (np.diff(t) > 0).all() else f'시각이 비었거나 순서가 어긋난 곳 {int((~np.isfinite(t)).sum()+(np.diff(t[np.isfinite(t)]) <= 0).sum())}곳'
def gaps(t, a, b):
    """all stretches without a sample that touch [a, b]: (from, to, length, edge). t increasing."""
    if not len(t) or t[-1] < a or t[0] > b: return [(a, b, b-a, True)]
    d = np.diff(t); k = np.flatnonzero((t[1:] > a) & (t[:-1] < b)); g = [(t[i], t[i+1], d[i], False) for i in k]
    return ([(a, t[0], t[0]-a, True)] if t[0] > a else [])+g+([(t[-1], b, b-t[-1], True)] if t[-1] < b else [])
def at(g, a): return f'시작 뒤 {g[0]-a:.1f}초에서 {g[2]:.3f}초'
def reference(T, a, b):
    if T is None: return [f(REF, ASK, '기준 궤적 파일이 없어 판단할 수 없음')]
    T = np.asarray(T, float).reshape(-1, 4)
    if w := bad_times(T[:, 0]): return [f(REF, ASK, w)]
    v = np.isfinite(T).all(1); g = gaps(T[v, 0], a, b); o = [x for x in g if x[2] > REF_GAP+EPS]; e = [x for x in g if x[3] and x[2] <= REF_GAP+EPS]; r = []
    if o: r.append(f(REF, OUT, f'0.5초를 넘는 공백 {len(o)}곳, 가장 긴 곳은 {at(max(o, key=lambda x: x[2]), a)}'))
    if e: r.append(f(REF, ASK, f'시작이나 끝이 {max(x[2] for x in e):.3f}초 비어 있음', True))
    if n := int((~v & (T[:, 0] >= a) & (T[:, 0] <= b)).sum()): r.append(f(REF, ASK, f'값이 빠진 줄 {n}개'))
    if v.any() and (np.abs(np.diff(T[v, 3])) >= np.pi).any(): r.append(f(REF, ASK, 'yaw가 한 번에 180° 이상 뜀(이어 붙이지 않은 각도)'))
    return r or [f(REF, PASS, f'가장 긴 간격 {max(x[2] for x in g):.3f}초')]
def state(U, a, b):
    if U is None: return [f(STATE, ASK, 'IMU와 odom 자료가 없어 판단할 수 없음')]
    if w := bad_times(U[:, 0]): return [f(STATE, ASK, w)]
    if not np.isfinite(U).all(): return [f(STATE, ASK, f'값이 빠진 줄 {int((~np.isfinite(U).all(1)).sum())}개')]
    m = max(gaps(U[:, 0], a, b), key=lambda x: x[2]); n = '1초 넘게 오래된 상태가 생김, ' if m[2] > STATE_AGE+EPS else ''
    return [f(STATE, ASK, n+'0.2초를 넘는 IMU 공백, '+at(m, a), True)] if m[2] > IMU_GAP+EPS else [f(STATE, PASS, f'가장 긴 간격 {m[2]:.3f}초')]
def ranges(X):
    if X is None: return [f(RANGE, ASK, '거리와 s 자료가 없어 판단할 수 없음')]
    if w := bad_times(X[:, 0]): return [f(RANGE, ASK, 'RF '+w)]
    s, z = X[:, 1], X[:, 2]; ok = (z > RMIN) & (z < RMAX); r = []
    if np.isinf(X).any() or (np.abs(s[np.isfinite(s)]) > 1.000001).any(): r.append(f(RANGE, ASK, '무한대 값이나 ±1을 벗어난 s가 있음'))
    if not ok.any() or not np.isfinite(s).any(): r.append(f(RANGE, ASK, '쓸 수 있는 거리나 s가 하나도 없음'))
    if n := int((np.isfinite(z) & ~ok).sum()): r.append(f(RANGE, ASK, f'0.5~15 m를 벗어난 거리 {n}개(채점에서는 버려짐)', True))
    return r or [f(RANGE, PASS, f'거리 {int(ok.sum())}개 모두 0.5~15 m')]
def completion(log):
    d, p, c, rf = (log.get(k) for k in ('segments_done', 'segments_planned', 'route_complete', 'rf_complete'))
    if c is False or (d is not None and p is not None and d < p): return [f(DONE, OUT, f'계획 {p}구간 중 {d}구간')]
    miss = [n for n, bad in (('구간 수', d is None or p is None or d != p), ('완주 기록', c is not True), ('RF 기록이 끝까지 됐다는 기록', rf is not True)) if bad]
    return [f(DONE, ASK, f'계획 {p}구간 중 {d}구간, 확인되지 않은 것: '+', '.join(miss))] if miss else [f(DONE, PASS, f'{p}구간 모두 완주')]
def clock(log):
    v = [log.get(k) for k in ('line_error_ns', 'wall_step_ns')]; k = [isinstance(x, (int, float)) and math.isfinite(x) for x in v]; o = [n for n, x, y in zip(('시계 오차', '벽시계 뜀'), v, k) if y and abs(x) > CLOCK_NS]; s = ', '.join(f'{n} '+(f'{x/1e6:.2f} ms' if y else '기록 없음') for n, x, y in zip(('시계 오차', '벽시계 뜀'), v, k))
    return [f(CLOCK, OUT if o else PASS if all(k) else ASK, s)]
def date(log):
    try: t = datetime.fromisoformat(log['started']); assert t.tzinfo
    except (KeyError, TypeError, ValueError, AssertionError): return [f(DATE, ASK, '시작 시각 기록이 없거나 시간대가 없음')]
    return [f(DATE, PASS if t > FREEZE else OUT, '시작 '+t.astimezone(FREEZE.tzinfo).strftime('%Y-%m-%d %H:%M KST'))]
def check(U, X, T, log, window=None):
    """window: (first, last) RF time when X itself is not at hand"""
    t = None if X is None else X[np.isfinite(X[:, 0]), 0]; w = window if window else (t.min(), t.max()) if t is not None and len(t) else None
    part = [f(REF, ASK, 'RF 시각이 없어 판단할 수 없음'), f(STATE, ASK, 'RF 시각이 없어 판단할 수 없음')] if w is None else reference(T, *w)+state(U, *w)
    r = part+completion(log)+clock(log)+date(log)+ranges(X); seen = log.get('confirmed') or {}
    for i in r:
        c = seen.get(i['item'])
        if i['status'] == ASK and i.pop('look') and c and c.get('by') and c.get('reason'): i.update(status=PASS, detail=i['detail']+f" ({c['by']} 확인: {c['reason']})")
        i.pop('look', None)
    q = {i['status'] for i in r}; return dict(verdict=OUT if OUT in q else ASK if ASK in q else PASS, items=sorted(r, key=lambda i: (OUT, ASK, PASS).index(i['status'])))
def log_from_run(d):
    """the log fields from the folder a drive leaves behind. What is not there stays None and is not a pass."""
    def rd(n): p = Path(d)/n; return json.loads(p.read_text()) if p.is_file() else {}
    R, C, K = rd('RESULT.json'), rd('collection/capture/route_completion.json'), rd('collection/capture/rf_stream/route_001/clock_fit.json')
    return dict(started=R.get('started_utc'), segments_done=C.get('station_index'), segments_planned=R.get('segment_count'), route_complete=R.get('route_complete'), rf_complete=(R.get('rf_stream') or {}).get('rf_complete'), line_error_ns=K.get('line_error_ns'), wall_step_ns=K.get('wall_step_ns'), source=Path(d).name)
def log_from(p): p = Path(p); return log_from_run(p) if p.is_dir() else json.loads(p.read_text())
def text(r): return '\n'.join([f"판정: {r['verdict']}"]+[f"  {i['status']:<7} {i['item']}: {i['detail']}" for i in r['items']])
if __name__ == '__main__':
    with np.load(sys.argv[1], allow_pickle=False) as z: r = check(z['U'], z['X'], z['Tr'], log_from(sys.argv[2]))
    print(text(r)); sys.exit((PASS, OUT, ASK).index(r['verdict']))
