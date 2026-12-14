"""Leave-one-burst-out: how far the fitted Tag->Pi clock line moves (ms, max over the run's span) when any one burst
is dropped, and the fit's residual without its worst burst. usage: loo.py VENDOR ROOT..."""
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1]); import clock_sync as cs
out = []
for root in sys.argv[2:]:
    for tj in sorted(Path(root).rglob('rf_stream/route_*/timesync.jsonl')):
        bursts = cs.load_bursts(tj.parent); fit = cs.session_fit(bursts)
        if fit.get('method') != 'stream_send_envelope':
            continue
        lo, hi = min(b['esp_us'] for b in bursts), max(b['esp_us'] for b in bursts)
        m = lambda f, e: f['slope_ns_per_us']*e + f['intercept_mono_ns']
        shift, worst_res = 0., None
        gaps = fit['burst_envelope_gap_ns']; w = max(range(len(gaps)), key=lambda i: gaps[i])
        for i in range(len(bursts)):
            rest = bursts[:i] + bursts[i+1:]
            if not any(not b.get('_stream') for b in rest):
                continue
            f = cs.session_fit(rest)
            shift = max(shift, max(abs(m(f, e) - m(fit, e)) for e in (lo, hi)) / 1e6)
            if i == w:
                worst_res = f['residual_abs_max_ns'] / 1e6
        name = Path(root).name + ':' + str(tj.parent.relative_to(root)).replace('\\', '/').split('/F6_execute')[0].split('RUNS/')[-1]
        out.append(dict(run=name, res=fit['residual_abs_max_ns']/1e6, loo_line_shift_ms=round(shift, 3),
                        res_without_worst_ms=worst_res and round(worst_res, 2)))
print(json.dumps(out, indent=1))
