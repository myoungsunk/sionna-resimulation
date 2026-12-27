"""stage4/gen/scripts/gen.py 원문을 읽어 산출 폴더, RT 전력의 출처, 맞춤 조건만 바꾼다. 환경변수 PALO_COND = A | B | C | D | F | G | X(=A′) | H | I | Y(=A″) (+ _mc: 누락 보정 대조)."""
import os, functools
from pathlib import Path
_V = Path(__file__).resolve().parents[3]; COND = os.environ['PALO_COND']; BANKS = dict(A='old', B='new', C='new', D='new180', F='newF', G='newF', X='oldF', H='newH', I='newH', Y='oldH')[COND[0]]; FITB = dict(A='old', B='old', C='new', D='old', F='old', G='newF', X='old', H='old', I='newH', Y='old')[COND[0]]
_S = (_V/'stage4/gen/scripts/gen.py').read_text(encoding='utf-8'); _a = "G = V/'stage4/gen'"; assert _S.count(_a) == 1
exec(compile(_S.replace(_a, "G = V/'ffd2/run4'/COND").replace("if __name__ == '__main__':", 'if False:'), 'gen_stage4', 'exec'), globals())
import bank as _bk
_cur = [BANKS]; _fit0, _cal0 = fit, calibrate_miss
@functools.lru_cache(None)
def _power(b, route):
    q = slots(route); z = np.load(_bk.CACHE[b]/f"obs_{'loop' if route == 'Loop' else 'bz'}.npz"); assert tuple(z['sha']) == _bk.SHA[b]
    k = np.flatnonzero(z['run'] == {'Zigzag': 'C2'}.get(route, route)); t = z['t'][k]; j = np.abs(t[None]-q.t.values[:, None]).argmin(1); gap = np.abs(t[j]-q.t.values); assert np.percentile(gap, 90) < 1e-3 and gap.max() < 2
    return db(z['PA'][k, 0, FP][j]), db(z['PB'][k, 0, FP][j]), z['tap'][k, 0, 0, 3][j] == 0, gap > 1e-3      # PA = 뱅크 첫째 = 로그 B, PB = 둘째 = 로그 A (H, I, Y 는 bank.py 가 두 뱅크를 맞바꾼다)
def power(route, gamma, *src):
    assert gamma == 0 and not src; pp, pm, t0, fill = _power(_cur[0], route); return pm, pp, t0, fill
def fit(*a, **k):
    """B, D, F, X, H, Y 는 기존 FFD 전력으로 적합한 A 의 계수(누락 보정 절편 포함)를 그대로 쓴다."""
    o = _cur[0]; _cur[0] = FITB
    try: c = _fit0(*a, **k); return _cal0(c) if COND.endswith('_mc') else c
    finally: _cur[0] = o
