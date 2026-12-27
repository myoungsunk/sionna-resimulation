"""Pick filter settings per method (10 candidates each) by mean heading RMSE on one route; they are then applied to the OTHER route."""
import json; from pathlib import Path; import pandas as pd
O = Path(__file__).resolve().parents[1]; R = pd.read_csv(O / 'run_tune/runs.csv', keep_default_na=False); R['m'] = R.config.map({'DR+1R+DLP': 'H2'}).fillna(R.config.str[3] .radd('R')); out = {}
T = R.groupby(['drive', 'm', 'kr', 'ks', 'rb0']).head_rmse_med.mean().reset_index(); T.to_csv(O / 'tune_grid.csv', index=False, float_format='%.5g'); assert (T.groupby(['drive', 'm']).size() == 10).all()
for dev, use in (('Loop', 'Zigzag'), ('Zigzag', 'Loop')):
    b = T[T.drive == dev].sort_values('head_rmse_med').groupby('m').first(); out[use] = {m: dict(ks=float(r.ks), rb0=float(r.rb0)) if m == 'H2' else dict(kr=float(r.kr), rb0=float(r.rb0)) for m, r in b.iterrows()}
(O / 'tune_choice.json').write_text(json.dumps(out, indent=1)); print(json.dumps(out)); print(T.pivot_table(index=['m', 'kr', 'ks', 'rb0'], columns='drive', values='head_rmse_med').round(2).to_string())
