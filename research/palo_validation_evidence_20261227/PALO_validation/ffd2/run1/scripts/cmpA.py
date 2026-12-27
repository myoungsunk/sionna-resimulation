"""A 의 G1-G6 산출을 stage4/gen/out 원본과 모든 칸에서 비교. 다르면 종료 코드 1."""
from pathlib import Path
import json, sys, pandas as pd
R = Path(__file__).resolve().parents[1]; O = R.parents[1]/'stage4/gen/out'; bad = 0; L = []
for f in ('picked_levels.json', 'coefficients.json', 'term_ladder.csv', 'real_stats.csv', 'holdout_G1_G4.csv', 'holdout_G6.csv', 'holdout_per_set.csv', 'holdout_G5_per_set.csv', 'holdout_G5.csv'):
    a, b = R/'A/out'/f, O/f; byte = a.read_bytes() == b.read_bytes()
    if f.endswith('json'): same = json.loads(a.read_text()) == json.loads(b.read_text()); m = 0. if same else float('nan')
    else:
        x, y = pd.read_csv(a), pd.read_csv(b); n = x.select_dtypes('number').columns; same = x.shape == y.shape and x.drop(columns=n).equals(y.drop(columns=n)); m = (x[n]-y[n]).abs().max().max(); same &= m == 0 and x[n].isna().equals(y[n].isna())
    bad += not same; L.append(dict(file=f, bytes_equal=byte, values_equal=same, max_abs_diff=m)); print(L[-1])
pd.DataFrame(L).to_csv(R/'out/repro_gates.csv', index=False); sys.exit(bad > 0)
