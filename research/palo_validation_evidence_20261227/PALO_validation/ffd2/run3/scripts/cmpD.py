"""run3 스크립트로 다시 돌린 D 가 run2 의 D 와 같은지."""
from pathlib import Path
import sys, pandas as pd
R = Path(__file__).resolve().parents[1]; L = [dict(file=f, bytes_equal=(R/'D/out'/f).read_bytes() == (R.parent/'run2/D/out'/f).read_bytes()) for f in ('coefficients.json', 'real_stats.csv', 'holdout_G1_G4.csv', 'holdout_G6.csv', 'holdout_per_set.csv', 'holdout_G5_per_set.csv', 'holdout_G5.csv')]
L = pd.DataFrame(L); L.to_csv(R/'out/repro_gates.csv', index=False); print(L.to_string()); sys.exit(int(not L.bytes_equal.all()))
