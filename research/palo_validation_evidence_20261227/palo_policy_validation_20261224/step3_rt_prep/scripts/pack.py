"""plans/*_poses.csv -> server/ 업로드 묶음. 위치가 같은 자세는 trace 하나를 공유한다(stage2 LOOP_POSES.csv 와 같은 방식).
마지막 두 위치는 대조용이다: 이미 추적된 Loop 위치를 같이 돌려 npz 바이트가 같은지 본다."""
import hashlib, csv
from pathlib import Path
import pandas as pd
B = Path(__file__).resolve().parents[1]; V = B.parents[2]/'PALO_validation'; S = B/'server'; S.mkdir(exist_ok=True); sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
COL = ['run', 'txn', 't_mono_s', 'x_map_m', 'y_map_m', 'z_m', 'yaw_rad', 'yaw_deg']; rd = lambda p: pd.read_csv(p, float_precision='round_trip')
L = rd(V/'stage2/loop_rt/trace/LOOP_POSES.csv').iloc[[0, 2400]].assign(run='CONTROL_Loop')
A = pd.concat([rd(p)[COL] for p in sorted((B/'plans').glob('dev*_poses.csv'))]+[L[COL]], ignore_index=True); seen = {}
A.insert(0, 'position_idx', [seen.setdefault(k, len(seen)) for k in zip(A.x_map_m, A.y_map_m, A.z_m)]); A['trace_file'] = [f'position_{i:05d}.npz' for i in A.position_idx]
assert (A.z_m == .232).all() and A.x_map_m.between(0, 12.258, inclusive='neither').all() and (A.y_map_m.abs() < .89).all() and not A.duplicated(['run', 'txn']).any()
A.to_csv(S/'ALL_POSES.csv', index=False, float_format='%.17g', lineterminator='\n')
with (V/'stage5/rt/placement_log.csv').open(encoding='utf-8') as f: r = list(csv.reader(f))
with (S/'placement_log.csv').open('w', newline='', encoding='utf-8') as f: csv.writer(f, lineterminator='\n').writerows([r[0]]+[q for q in r if 'C0' in q])
code = (V/'stage5/rt/code/trace_multi.py').read_bytes(); assert hashlib.sha256(code).hexdigest() == '35b56cbe21cd626cdaf60e2c9f5674f00a6da9d90177bc0aba3c8f4506437483'; (S/'trace_multi.py').write_bytes(code)
sh = (V/'stage5/rt/code/run_multi.sh').read_bytes().decode()       # 이미지, 마운트, 환경은 그대로. 완료 검사 대상만 C0 로 줄이고 시작 전 부하 확인을 넣는다
for o, n in (('for c in C0 C1 C2 C3 C4 C5 C6 C7; do', 'for c in C0; do'), ('mkdir -p cache scratch "logs/$kind"', 'free=$(top -bn2 -d2 | awk \'/%Cpu/{for(i=1;i<=NF;i++) if($i ~ /^id/) v=$(i-1)} END{print int(v*1.28)}\'); echo "idle_cores=$free"; (( free >= workers + 4 )) || { echo "서버 혼잡: 실행하지 않음"; exit 75; }\nmkdir -p cache scratch "logs/$kind"')): assert sh.count(o) == 1, o; sh = sh.replace(o, n)
(S/'run_multi.sh').write_text(sh, encoding='utf-8', newline='\n')
ref = {l.split()[1]: l.split()[0] for l in (V/'stage2/loop_rt/trace/SERVER_SHA256SUMS').read_text().splitlines()}
(S/'CONTROL_SHA256SUMS').write_text(''.join(f"{ref[f]}  trace/{A[A.run == 'CONTROL_Loop'].trace_file.iloc[i]}\n" for i, f in enumerate(L.trace_file)), newline='\n')
N = ['ALL_POSES.csv', 'placement_log.csv', 'trace_multi.py', 'run_multi.sh', 'CONTROL_SHA256SUMS']; (S/'PRE_RT_SHA256SUMS').write_text(''.join(f'{sha(S/n)}  {n}\n' for n in N), newline='\n')
print(A.groupby('run', sort=False).agg(rows=('txn', 'size'), positions=('position_idx', 'nunique')).to_string(), f'RT 위치 {len(seen)}', (S/'CONTROL_SHA256SUMS').read_text(), sep='\n')
