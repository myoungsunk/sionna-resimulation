"""포트 전력, trace 목록, s 잔차(관측 - M4, 참 자세), qa.json 을 남긴다."""
import json, platform, sys
sys.dont_write_bytecode = True
import numpy as np, pandas as pd, scipy
from pipeline import *
sys.path.insert(0, str(GEN/'scripts')); import gen, hashlib
O = D/'out'; sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest(); L = []
for b in range(6):
    for f in FAMS:
        t = tag(b, f); P = pd.read_csv(W/f'poses/{t}.csv', float_precision='round_trip'); z = np.load(GEN/f'cache/pw_{t}_0.npz'); assert np.array_equal(pd.read_csv(W/f'poses/{t}.csv').t_mono_s, z['t'])
        L.append(P[['run', 'txn', 't_mono_s', 'x_map_m', 'y_map_m', 'yaw_deg', 'trace_file']].assign(rt_pA_db=gen.db(z['PB']), rt_pB_db=gen.db(z['PA']), first_tap_undetected=z['tap'] == 0))
L = pd.concat(L); assert np.isfinite(L[['rt_pA_db', 'rt_pB_db']]).all().all(); L.to_csv(O/'port_power_dev48.csv.gz', index=False)
R = []
for c in ('R0', 'R1'):
    for b, f, r in JOBS:
        o = pd.read_csv(D/f'obs/{c}/{tag(b, f)}_r{r:02d}.csv'); e = (o.s-gen.M4.hs(o.x.values, o.yaw.values)[0]).dropna(); R.append((c, f, b, r, e.mean(), np.sqrt((e**2).mean())))
R = pd.DataFrame(R, columns=['condition', 'family', 'block', 'rep', 'mean', 'rms']); R.to_csv(O/'s_residual_vs_M4_by_input.csv', index=False); print(R.groupby(['condition', 'family'])[['mean', 'rms']].mean().unstack(0).loc[list(FAMS)].round(3))
m = json.loads((D/'rt/C0/RUN_MANIFEST.json').read_text()); s = json.loads((O/'summary_qa.json').read_text())
q = dict(status='DEVELOPMENT_ONLY', checks=s, rt=dict(host='Snowball', path='/home/KMS/palo_policy_validation_20261224/dev48/C0', log=(D/'rt/all.log').read_text().splitlines(), positions=m['locations'], missing=m['missing_tasks'], failures=m['failure_log'], controls='byte-identical', versions=m['versions'], image=m['image'], solver_config=m['solver_config'], input_code_sha256=m['input_code_sha256'], manifest_sha256=sha(D/'rt/C0/RUN_MANIFEST.json'), trace_sums_sha256=sha(D/'rt/C0/SERVER_SHA256SUMS')), first_tap_undetected=int(L.first_tap_undetected.sum()),
         post=dict(host='local', python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__, pandas=pd.__version__), prerun_sha256=sha(D/'PRERUN_KO.md'), code={p.name: sha(p) for p in sorted((D/'scripts').glob('*.py'))}, kit_zip_sha256=sha(D.parent/'inputs/PALO-policy-kit.zip'), gen_tree=json.loads((O/'gen_tree_sha256.json').read_text(encoding='utf-8')), out={p.name: sha(p) for p in sorted(O.glob('*')) if p.is_file() and p.name != 'qa.json'})
(D/'qa.json').write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding='utf-8'); print('tap0', q['first_tap_undetected'])
