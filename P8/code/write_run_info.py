"""P8 해시 기록. 저장소 루트에서: python -B write_run_info.py -> P8/run_info.json"""
import hashlib, json, platform, sys, datetime
from pathlib import Path
import numpy, scipy, pandas
D = Path('research/pol_heading_causal_20261221/P8'); h = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
I = Path('meas_ffd_ekf_results'); K = Path('artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git')
inputs = ['run_measured_ffd_ekf.py', 'meas_ffd_forward.py', I/'local_dev/run_measured_ffd_ekf.py', 'deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip', K/'LP_plus45_bank.npz', K/'LP_minus45_bank.npz',
          I/'phase2b_final_check/phase2b_parity.json', I/'phase2_short_cache/short_routes_export_report.json', I/'phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv',
          'research/pol_heading_causal_20261221/P2/runs/grid_l3.npz', 'research/pol_heading_causal_20261221/P5/results/poses.csv', 'research/pol_heading_causal_20261221/P6/results/run_metrics.csv', 'research/pol_heading_causal_20261221/P7/code/fusion_model.py',
          'artifacts/RA_SWFG_TRACK_B_V3_20261211/deliverables_track_b_v3/ablation_summary.csv', 'research/pol_heading_causal_20261221/P0/runs/huber_rf_full/RF_COMPONENT_METRICS.csv', 'research/pol_heading_causal_20261221/P0/runs/huber_rf_full/RF_COMPONENT_TRACE.csv.gz']
inputs += sorted(str(p) for r in ('B', 'C2') for p in (I/f'phase1_inputs/bc2/ekf_export/rf_txn_{r}.csv', I/f'phase1_inputs/reference_precompute/mapicp_{r}.pkl'))
inputs += sorted(str(p) for p in (I/'phase2_short_cache').glob('*/*.csv'))
main = sorted((D/'runs/main').glob('*/*.npz')); assert not any('.tmp.' in p.name for p in main)
info = dict(created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), python=sys.version.split()[0], platform=platform.platform(), numpy=numpy.__version__, scipy=scipy.__version__, pandas=pandas.__version__,
            commands={'main': 'python -B P8/code/run_main.py dev 8 && python -B P8/code/run_main.py main 10 (재부팅 뒤 같은 main 명령으로 재개)', 'horizon': 'python -B P8/code/run_horizon.py 14', 'analysis': 'python -B P8/code/analyze_main.py; analyze_sim.py; figures.py'},
            seeds=dict(ekf=list(range(10, 30)), synthetic_and_bootstrap=20261221),
            plan_first_sha256=(D/'runs/plan_first_sha.txt').read_text(encoding='utf8').split()[0], plan_now_sha256=h(D/'PLAN_KO.md'),
            code={p.name: h(p) for p in sorted((D/'code').glob('*.*')) if p.suffix in ('.py', '.sh')},
            inputs={str(p).replace('\\', '/'): h(p) for p in inputs},
            results={p.name: h(p) for p in sorted((D/'results').glob('*'))}, figures={p.name: h(p) for p in sorted((D/'figures').glob('*.png'))},
            main_outputs=dict(n=len(main), sha256_of_listing=hashlib.sha256(''.join(f'{p.relative_to(D)} {h(p)}\n' for p in main).encode()).hexdigest()))
(D/'run_info.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf8'); print(len(info['inputs']), 'inputs', len(main), 'main outputs')
