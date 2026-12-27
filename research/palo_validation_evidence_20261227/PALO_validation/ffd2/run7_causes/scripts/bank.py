"""뱅크 선택. 다른 모듈보다 먼저 import 한다. 환경변수 PALO_BANK = old | new."""
import os, sys, hashlib
from pathlib import Path
sys.dont_write_bytecode = True
V = Path(__file__).resolve().parents[3]; RUN = V/'ffd2/run7_causes'; RUN4 = V/'ffd2/run4'; RUN3 = V/'ffd2/run3'; RUN2 = V/'ffd2/run2'; RUN1 = V/'ffd2/run1'; sys.path[:0] = [str(V/'stage2/post/scripts'), str(V/'stage1/scripts')]
import s1, rtpost, numpy as np
DIR = dict(old=s1.BANK, new=Path(r'C:\Users\Myoungsun Kim\Documents\Codex\2026-12-22\ffd\outputs\RT_257'))
SHA = dict(old=('b29ae471a64617eacb0cf02ddbbcc3b2db190de171fba85f05dddb9cec0c453b', '39729fe9f02cf80119a8492be8fcc43e08e2e9e00beebda2909e7c9819c76eb9'), new=('f88f80e0dfa48cf3857b08251ce1282070e0f222c03ab75c43f30da951b64683', '8070ea2e627c3ab59375af742ce9891ec2b7d9a3e386296094996154b0e914e6'))
CACHE = {k: RUN1/'cache'/f'{a[:8]}_{b[:8]}' for k, (a, b) in SHA.items()}      # run1 의 관측은 읽기만 한다
DIR['new180'], SHA['new180'] = DIR['new'], SHA['new']; CACHE['new180'] = RUN2/'cache'/(CACHE['new'].name+'_tag180')
for _k, _b in (('newF', 'new'), ('oldF', 'old')): DIR[_k], SHA[_k] = DIR[_b], SHA[_b]; CACHE[_k] = RUN3/'cache'/(CACHE[_b].name+'_tag180_anchor180')
for _k, _b in (('newH', 'new'), ('oldH', 'old')): DIR[_k], SHA[_k] = DIR[_b], SHA[_b]; CACHE[_k] = RUN4/'cache'/(CACHE[_b].name+'_tag180_anchor180_ports')
TURN = dict(old=0, new=0, new180=180, newF=180, oldF=180, newH=180, oldH=180)      # 태그 장착 방향 (deg)
ANCHOR = {k: np.diag([-1., 1., -1.] if k[-1] in 'FH' else [1., -1., -1.]) for k in TURN}      # 앵커 회전. RT 합성과 직접파 모델 두 곳에 넣는다
_sub = s1.sub
def _swapped(name, n): return _sub({'LP_plus45': 'LP_minus45', 'LP_minus45': 'LP_plus45'}[name], n)
def use(k):
    s1.sub = _swapped if k[-1] == 'H' else _sub      # H: 첫째 = LP-45 = 앵커 송신 = 로그 B, 둘째 = LP+45 = 로그 A
    rtpost.ANCHOR_ROT = s1.F.RX180 = ANCHOR[k]; s1.BANK = DIR[k]; s1.CACHE = RUN/'cache'/CACHE[k].name; s1.CACHE.mkdir(parents=True, exist_ok=True); return k
def verify(k):
    for n, h in zip(('LP_plus45', 'LP_minus45'), SHA[k]): assert hashlib.file_digest((DIR[k]/f'{n}_bank.npz').open('rb'), 'sha256').hexdigest() == h, (k, n)
NAME = use(os.environ.get('PALO_BANK', 'old'))
