"""gen.py 가 읽는 파일만 dev48/work/tree 로 복사하고 원본과 해시를 대조한다. 원본에는 쓰지 않는다."""
import hashlib, json, shutil
from pathlib import Path
D = Path(__file__).resolve().parents[1]; B = Path('D:/SLAM_bot'); T = D/'work/tree'; sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
V = 'PALO_validation'; A = f'{V}/stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'; C = 'research/pol_heading_causal_20261221'
F = [f'{V}/stage4/gen/scripts/gen.py', f'{V}/stage4/gen/out/meas_txn.csv', f'{V}/stage3/scripts/common.py', f'{V}/stage2/post/scripts/rtpost.py', f'{V}/stage2/post/out/loop/obs.npz', f'{V}/stage2/post/out/bz/obs.npz', f'{V}/stage2/loop_rt/trace/LOOP_POSES.csv',
     f'{V}/stage1/scripts/s1.py', f'{V}/stage0/scripts/lib.py', f'{V}/stage0/src/repo/research/awpl_rotation_info_20261221/code/ffd_los.py', f'{A}/supplementary_inputs/B.npz', f'{C}/P4/server_trace/DYNAMIC_8RUNS_POSES.csv', f'{C}/P3/code/ref/pattern_apply.py']
F += [p.relative_to(B).as_posix() for p in (B/A/'c6_snapshot').rglob('*') if p.is_file()]; H = {}
for f in F: q = T/f; q.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(B/f, q); H[f] = sha(q); assert H[f] == sha(B/f)
(T/V/'stage4/gen/cache').mkdir(exist_ok=True)
for n in ('LP_plus45', 'LP_minus45'): f = f'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/{n}_bank.npz'; H[f+' (원본 직접 읽음)'] = sha(B/f)
(D/'out/gen_tree_sha256.json').write_text(json.dumps(H, indent=1, ensure_ascii=False), encoding='utf-8'); print(len(F), 'files', H[F[0]][:12])
