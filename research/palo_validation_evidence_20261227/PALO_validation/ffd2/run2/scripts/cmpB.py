"""run2 스크립트로 다시 돌린 B 가 run1 의 B 와 같은지."""
from pathlib import Path
import sys, pandas as pd
R = Path(__file__).resolve().parents[1]; L = [dict(file=f, bytes_equal=(R/'B/out'/f).read_bytes() == (R.parent/'run1/B/out'/f).read_bytes()) for f in ('coefficients.json', 'real_stats.csv', 'holdout_G1_G4.csv', 'holdout_G6.csv', 'holdout_per_set.csv', 'holdout_G5_per_set.csv', 'holdout_G5.csv')]
L = pd.DataFrame(L); L.to_csv(R/'out/repro_gates.csv', index=False); print(L.to_string()); sys.exit(int(not L.bytes_equal.all()))
