"""Claim C: clock-fit residuals and their heading equivalent.
Loop clock_fit = 1690fb5b:b_loop3_rf/collection/capture/rf_stream/route_001/clock_fit.json (extracted to /home/user/work/r30x);
Zigzag clock_fit = research/cir_ekf_b_c2_20261215/stage/inputs/C2/collection/capture/rf_stream/route_001/clock_fit.json (R13 C2).
Heading equivalent: d(t) = wrap(ref(t+dt) - ref(t)) at the scored RF epochs; also the Table I effect of scoring against the shifted reference."""
import json, numpy as np, pandas as pd
from common import *
cf = {'Loop': json.load(open('/home/user/work/r30x/clock_fit.json')),
      'Zigzag': json.load(open(REPO/'research/cir_ekf_b_c2_20261215/stage/inputs/C2/collection/capture/rf_stream/route_001/clock_fit.json'))}
loo = {r['run']: r for r in json.load(open('/home/user/work/r30x/loo_t5.json'))}
rows = []
for route in ['Loop', 'Zigzag']:
    c = cf[route]; Tr = load_route(route)['Tr']; t, _, _ = load_series(route, 'H2')
    base = table(route)
    shifts = {'residual_abs_max': c['residual_abs_max_ns']*1e-9}
    if route == 'Loop': shifts['loo_line_shift (honest, clock_check)'] = loo['r30_b_loop3_rf:run_b_loop3_rf']['loo_line_shift_ms']*1e-3
    for name, dt in shifts.items():
        for sgn in (+1, -1):
            ref0 = np.interp(t, Tr[:, 0], Tr[:, 3]); ref1 = np.interp(t + sgn*dt, Tr[:, 0], Tr[:, 3])
            d = np.rad2deg(wrap(ref1 - ref0))
            res = table(route, (Tr[:, 0] - sgn*dt, Tr[:, 3]))   # ref_new(t) = ref(t + sgn*dt)
            rows.append(dict(route=route, shift=name, dt_ms=sgn*dt*1e3, residual_abs_max_ms=c['residual_abs_max_ns']*1e-6,
                             uncertainty_max_ms=c['uncertainty_ns_max']*1e-6, acc_2ms=c['acceptance']['residual_abs_max_le_2ms'],
                             acc_5ms=c['acceptance']['uncertainty_max_le_5ms'], head_diff_rms_deg=np.sqrt((d**2).mean()),
                             head_diff_max_deg=np.abs(d).max(),
                             **{f'{a}_shifted': res[a]['median'] for a in ARMS}, **{f'{a}_base': base[a]['median'] for a in ARMS}))
df = pd.DataFrame(rows); print(df.round(4).to_string()); df.to_csv(OUT/'claim_C_clock_shift.csv', index=False)
