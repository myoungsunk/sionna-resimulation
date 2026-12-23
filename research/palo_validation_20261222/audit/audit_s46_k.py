"""Audit: reproduce two 'changes the result' findings of lane K with my own inputs."""
import csv, json, subprocess, sys, random, os
T = sys.argv[1]; W = sys.argv[2]; random.seed(3)
H = 'block_id,design_id,n_expected,n_scored_h10,n_scored_h1g,n_scored_h2,n_scored_h3,L_h10,L_h1g,L_h2,L_h3,p95_h2_m,p95_h3_m,out2_h2,out2_h3,fail_h2,fail_h3,outage_h2_s,outage_h3_s'.split(',')
base = [[100]*5 + [8, 7.5, 5, 5 - g, .30, .30 - .01*i, .10, .09 - .005*i, .20, .20 - f, 3, 2.5 + .1*i] for i, (g, f) in enumerate([(3, .2), (-.4, .02), (2.5, .15), (-.2, .03), (.6, .12)])]
def run(tag, ids_rows):
    ids = [i for i, _ in ids_rows]; b = f'{W}/{tag}.csv'; c = f'{W}/{tag}.json'; o = f'{W}/{tag}_out.csv'
    for f in (b, c, o):
        if os.path.exists(f): os.remove(f)
    with open(b, 'w', newline='') as f: w = csv.writer(f); w.writerow(H); [w.writerow([i, 'D1'] + r) for i, r in ids_rows]
    json.dump(dict(design_id='D1', block_ids=ids, min_blocks=len(ids), alpha=.05, min_gain=.5, min_dpol=.1, pos_ni_pct=10, out2_ni_pp=5, fail_ni_pp=2, outage_ni_s=1, outage_cap_s=10, fail_improve_pp=5, seed=1, draws=20000, denominator_policy='x', loss_unit='deg', loss_definition='x', failure_definition='x'), open(c, 'w'))
    r = subprocess.run([sys.executable, '-B', f'{T}/paired_blocks.py', '--input', b, '--config', c, '--out', o], capture_output=True, text=True)
    print(tag, 'exit', r.returncode, (open(o).read().splitlines()[-1][:160] if os.path.exists(o) else r.stderr.strip()[-160:]))
run('five', [(f'b{i}', r) for i, r in enumerate(base)])
run('dup40', [('b' + '0'*k + str(i), r) for k in range(8) for i, r in enumerate(base)])
