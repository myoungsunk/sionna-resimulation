"""Recover the FINALIZE of a v4 LiDAR route capture that failed in FINALIZE (B R13: GRAPH_SNAPSHOT_STALE in
callback_track; the partial rf_odom.jsonl lost the callback history of the first part of the run to the ring buffer).

Audit decisions (12-11): originals are read only; output goes to a new copy folder; the recovered capture is never
COMPLETE: status FINALIZE_RECOVERED, the original failure, cleanup_errors and stop_reason stay as they are.
Front part (before the first callback-based row of the original rf_odom): the run's own callback_track on the loop rows
with the callback history taken from runtime_diagnostics.jsonl ODOM rows (written in the same odom callback: same
source_mono and pose); from that row on the original rows stay. Then the run's own rf_route_labels.publish, seal_capture.
verify_capture accepts only COMPLETE / CONTROLLED_STOP without failure, and the kit is not changed for this: the tool
verifies a separate view (the same files, capture.json with status CONTROLLED_STOP and without failure/cleanup_errors/
recovery), sealed in its own folder, and records that report. Verification is of this machine only.

Usage (WSL, numpy): python3 -IB recover_finalize.py --capture <original capture dir> --output <new dir>
                    --app <kit/runtime/F6_E1_10cm of the run's package> --vendor <vendor/candidate/runtime>
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import statistics
import sys

STATUS = 'FINALIZE_RECOVERED'
SOURCE = 'runtime_diagnostics.jsonl:ODOM'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rows_of(path):
    with open(path, encoding='utf-8') as source:
        return [json.loads(line) for line in source]


def label_summary(table):
    return dict(rows=len(table['rows']), status=dict(sorted(Counter(r['status'] for r in table['rows']).items())))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--capture', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--app', type=Path, required=True)
    ap.add_argument('--vendor', type=Path, required=True)
    a = ap.parse_args()
    sys.path[:0] = [str(a.app), str(a.vendor)]
    from offset_cal.lidar_route_collect import _write_track, callback_track
    from offset_cal.lidar_route_evidence import CONTROLLED_STOP, seal_capture, verify_capture
    from offset_cal.rf_route_labels import LABEL_FILE, ODOM_FILE, publish
    from offset_cal.common import save

    src = a.capture.resolve(strict=True)
    doc0 = json.loads((src / 'capture.json').read_bytes())
    if doc0.get('status') != 'FAILED' or 'rf_stream' not in doc0['plan'] or doc0.get('finalize_started_mono') is None:
        raise SystemExit('NOT_A_FINALIZE_FAILURE')
    inputs = {name: sha(src / name) for name in ('capture.json', ODOM_FILE, LABEL_FILE, 'runtime_diagnostics.jsonl')}
    out = a.output
    out.mkdir(parents=True)          # must be new
    cap, rec, view = out / 'capture', out / 'recovery', out / 'verify_view'
    shutil.copytree(src, cap)
    rec.mkdir()
    (cap / ODOM_FILE).rename(rec / ('original_' + ODOM_FILE))
    (cap / LABEL_FILE).rename(rec / 'original_partial_labels.json')

    # --- rf_odom: the front part from the diagnostics history, the rest as recorded
    old = rows_of(rec / ('original_' + ODOM_FILE))
    t0 = next(r['source_mono'] for r in old if r['correction'] != 'LOOP')
    diag = [(r['source_mono'], r['pose']) for r in rows_of(cap / 'runtime_diagnostics.jsonl') if r['event'] == 'ODOM']
    if any(len(p) != 3 or not all(map(math.isfinite, p)) for _, p in diag):
        raise SystemExit('DIAG_ODOM_POSE')
    known = {(r['source_mono'], tuple(r['raw_odom'])) for r in old if r['correction'] != 'LOOP'}
    diag_after = {(t, tuple(p)) for t, p in diag if t >= t0}
    missing = len(known - diag_after)                # every recorded callback row must be a diagnostics ODOM row
    if missing:
        raise SystemExit('DIAG_ODOM_NOT_THE_CALLBACK_HISTORY:%d' % missing)
    loop_front = [r for r in old if r['source_mono'] < t0]
    if any(r['correction'] != 'LOOP' for r in loop_front):
        raise SystemExit('FRONT_NOT_LOOP_ONLY')
    boundary = next(r for r in old if r['source_mono'] >= t0 and r['correction'] == 'LOOP')
    strip = lambda r: {k: r[k] for k in ('source_mono', 'raw_odom', 'corrected_odom')}
    front = [r for r in callback_track([strip(r) for r in loop_front] + [strip(boundary)],
                                        [(t, p) for t, p in diag if t < t0]) if r['source_mono'] < t0]
    new = front + [r for r in old if r['source_mono'] >= t0]
    if any(b['source_mono'] <= a_['source_mono'] for a_, b in zip(new, new[1:])):
        raise SystemExit('TRACK_ORDER')
    _write_track(cap / ODOM_FILE, new)
    # cross-check: the whole run recomputed from the recorded LOOP rows and the diagnostics history vs the kept rows
    whole = {r['source_mono']: r for r in callback_track([strip(r) for r in old if r['correction'] == 'LOOP'], diag)}
    kept_diff = [max(math.dist(r['corrected_odom'][:2], whole[r['source_mono']]['corrected_odom'][:2]),
                     abs(math.remainder(r['corrected_odom'][2] - whole[r['source_mono']]['corrected_odom'][2], math.tau)))
                 for r in old if r['source_mono'] >= t0 and r['source_mono'] in whole]

    # --- labels, as FINALIZE does
    doc = json.loads((cap / 'capture.json').read_bytes())
    doc['rf_stream'] = publish(cap, doc['rf_stream'], doc['lidar_estimate'], doc['endpoints'][0], doc['config'],
                               doc['plan'], doc.get('reference_switches') or [])
    old_labels = json.loads((rec / 'original_partial_labels.json').read_bytes())
    new_labels = json.loads((cap / LABEL_FILE).read_bytes())
    key = lambda r: (r['identity']['t_begin_mono_ns'], r['identity'].get('txn'))
    before = {key(r): r for r in old_labels['rows']}
    moved, changed_status = [], Counter()
    for r in new_labels['rows']:
        o = before.get(key(r))
        if o is None or int(r['identity']['t_begin_mono_ns']) / 1e9 >= t0:
            continue
        if o['status'] != r['status']:
            changed_status[f"{o['status']}->{r['status']}"] += 1
        if o.get('odom') and r.get('odom'):
            moved.append(math.dist(o['odom']['corrected_odom'][:2], r['odom']['corrected_odom'][:2]))

    # --- the verification view (kit verifier unchanged), then the recovered capture itself
    shutil.copytree(cap, view)
    view_doc = {k: v for k, v in doc.items() if k not in ('failure', 'cleanup_errors')}
    view_doc['status'] = CONTROLLED_STOP if doc['stop_reason'] else 'ROUTE_CAPTURE_COMPLETE'
    save(view / 'capture.json', view_doc)
    view_pin = seal_capture(view)
    report = verify_capture(view, view_pin, doc['plan'], drive_settings=(doc.get('lidar_corrections') or {}).get('params'))

    recovery = dict(schema='f6_finalize_recovery/v1', callback_history_source=SOURCE, front_end_mono=t0,
                    original_status='FAILED', original_capture_sha256=inputs['capture.json'],
                    view_status=view_doc['status'], view_seal_sha256=view_pin,
                    verified_on='this machine only: ' + platform.platform())
    doc.update(status=STATUS, recovery=recovery)     # failure, cleanup_errors, stop_reason, segments unchanged
    save(cap / 'capture.json', doc)
    pin = seal_capture(cap)
    if {k: v for k, v in doc.items() if k not in ('failure', 'cleanup_errors', 'recovery', 'status')} != \
            {k: v for k, v in view_doc.items() if k != 'status'}:
        raise SystemExit('VIEW_DIFFERS')
    seal_view = json.loads((view / 'capture_seal.json').read_bytes())['files']
    seal_cap = json.loads((cap / 'capture_seal.json').read_bytes())['files']
    if {k for k in seal_cap if seal_cap[k] != seal_view.get(k)} != {'capture.json'} or set(seal_cap) != set(seal_view):
        raise SystemExit('SEAL_MEMBERS_DIFFER')

    med = lambda v: statistics.median(v) if v else None
    summary = dict(
        recovery, inputs=inputs, recovered_seal_sha256=pin, status=STATUS, stop_reason=doc['stop_reason'],
        segments=len(doc['segments']), plan_steps=len(doc['plan']['steps']), failure=doc['failure'],
        rf_odom=dict(before=dict(rows=len(old), correction=dict(Counter(r['correction'] for r in old))),
                     after=dict(rows=len(new), correction=dict(Counter(r['correction'] for r in new))),
                     front_rows_before=len(loop_front), front_rows_after=len(front),
                     diag_odom_rows=len(diag), recorded_callback_rows_missing_from_diag=missing,
                     kept_rows_vs_whole_recompute_max=max(kept_diff) if kept_diff else None,
                     kept_rows_vs_whole_recompute_nonzero=sum(d > 1e-9 for d in kept_diff)),
        labels=dict(before=label_summary(old_labels), after=label_summary(new_labels),
                    front_status_changes=dict(changed_status),
                    front_position_change_m=dict(n=len(moved), max=max(moved) if moved else None, median=med(moved)),
                    partial_marker_before='partial' in old_labels, partial_marker_after='partial' in new_labels),
        view_report=dict(status=report['status'], steps=report['steps'], keyframes=report['keyframes'],
                         corrections_applied=report['corrections_applied'],
                         rf={k: v for k, v in (report['rf'] or {}).items() if not isinstance(v, (list, dict))}))
    save(rec / 'RECOVERY.json', summary, exclusive=True)
    print(json.dumps(summary, indent=1, default=str))


if __name__ == '__main__':
    main()
