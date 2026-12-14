"""Survey of Tag clock fits (read-only): per route folder, the recorded fit, each burst's least send->stamp gap,
and what the gap distribution says. usage: survey.py VENDOR_HOST_DIR ROOT..."""
import json, sys, statistics
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import clock_sync as cs
rows = []
for root in sys.argv[2:]:
    for tj in sorted(Path(root).rglob('rf_stream/route_*/timesync.jsonl')):
        run = tj.parent
        rec = json.loads((run/'clock_fit.json').read_text())
        bursts = cs.load_bursts(run)
        fit = cs.session_fit(bursts)                     # recomputed with the kit's own code
        same = abs(fit['residual_abs_max_ns'] - rec['residual_abs_max_ns']) < 1
        name = str(run.relative_to(root)).split('/RUNS/')[-1].split('/F6_execute')[0] if '/RUNS/' in str(run.relative_to(root)).replace('\\','/') else Path(root).name
        name = Path(root).name + ':' + str(run.relative_to(root)).replace('\\','/').split('/F6_execute')[0].split('RUNS/')[-1]
        if fit.get('method') != 'stream_send_envelope':
            rows.append(dict(run=name, method='quiet', bursts=fit['bursts'], base=fit['baseline_s'], res=fit['residual_abs_max_ns']/1e6, same=same))
            continue
        x0 = bursts[0]['samples'][0]['esp_us']; s = fit['slope_ns_per_us']; c = fit['command_delay_ns']
        a = fit['intercept_mono_ns'] - c + s*x0
        st = [b for b in bursts if b.get('_stream')]
        allgaps = [(a + s*(q['esp_us']-x0)) - (q['mono_mid_ns'] - q['rtt_ns']/2) for b in st for q in b['samples']]
        f2 = sum(g <= 2e6 for g in allgaps)/len(allgaps)
        gaps = fit['burst_envelope_gap_ns']
        worst = max(range(len(gaps)), key=lambda i: gaps[i])
        # quiet-only line (start/end bursts, old fit) vs the envelope line at the stream bursts' times
        qb = [b for b in bursts if not b.get('_stream')]
        q = cs.session_fit(qb) if len(qb) >= 2 else None
        dq = max(abs((q['slope_ns_per_us']*b['esp_us'] + q['intercept_mono_ns']) - (s*b['esp_us'] + fit['intercept_mono_ns'])) for b in bursts)/1e6 if q else None
        n8 = statistics.median(len(b['samples']) for b in st)
        rows.append(dict(run=name, method='stream', bursts=len(bursts), stream=len(st), base=fit['baseline_s'],
                         res=fit['residual_abs_max_ns']/1e6, same=same, worst=worst,
                         second=sorted(gaps)[-2]/1e6, gaps_ms=[round(g/1e6,2) for g in gaps],
                         frac_le2=f2, p_burst_miss=(1-f2)**n8, p_run_miss=1-(1-(1-f2)**n8)**len(st),
                         drift=fit['drift_ppm'], qdrift=fit['quiet_bursts_drift_ppm'], quiet_vs_env_ms=dq,
                         arrival_minus_fit_ppm=(fit.get('result_arrival_check') or rec.get('result_arrival_check') or {}).get('drift_minus_fit_ppm')))
print(json.dumps(rows, indent=1))
