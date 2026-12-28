"""Tests of eligibility.py (written before it). python3 -m unittest -v test_eligibility
Synthetic drive: 100 s, IMU every .05 s, RF every .3 s, reference every .1 s, all on one clock. No heading error is computed except in the last class, which
shows on a copy of a measured drive that the 1-second scorer alone does not see a .7 s reference gap."""
import unittest, tempfile, json, subprocess, sys, os
from pathlib import Path
import numpy as np
import eligibility as E
A0, B0 = 1000., 1100.
OK = dict(started='2026-12-30T10:00:00+09:00', segments_done=25, segments_planned=25, route_complete=True, rf_complete=True, line_error_ns=804554, wall_step_ns=491)
def drive():
    u = np.arange(A0-2, B0+2, .05); x = np.arange(A0, B0+1e-9, .25); t = np.round(np.arange(A0-2, B0+2, .1), 6)
    return np.c_[u, np.full(len(u), .0015), np.zeros(len(u))], np.c_[x, np.full(len(x), .3), np.full(len(x), 4.)], np.c_[t, .03*(t-A0), 0*t, 0*t]
def hole(T, a, b): return T[(T[:, 0] <= a+1e-9) | (T[:, 0] >= b-1e-9)]
def with_row(T, *times): return np.array(sorted(map(tuple, np.r_[T, [(t, 0, 0, 0) for t in times]])))
def st(r, item): return next(i['status'] for i in r['items'] if i['item'] == item)
class Reference(unittest.TestCase):
    def ref(self, T): U, X, _ = drive(); r = E.check(U, X, T, OK); return st(r, E.REF), r['verdict']
    def test_clean_drive_passes(self): U, X, T = drive(); r = E.check(U, X, T, OK); self.assertEqual(r['verdict'], E.PASS, r)
    def test_gap_0_7_between_grid_points_is_out(self): self.assertEqual(self.ref(hole(drive()[2], 1050.1, 1050.8)), (E.OUT, E.OUT))
    def test_gap_0_7_over_a_grid_point_is_out(self): self.assertEqual(self.ref(hole(drive()[2], 1049.7, 1050.4))[0], E.OUT)
    def test_gap_0_4_is_no_gap(self): self.assertEqual(self.ref(hole(drive()[2], 1050.1, 1050.5))[0], E.PASS)
    def test_gap_0_499_is_no_gap(self): self.assertEqual(self.ref(with_row(hole(drive()[2], 1050.1, 1050.7), 1050.599))[0], E.PASS)
    def test_gap_0_500_is_no_gap(self): self.assertEqual(self.ref(hole(drive()[2], 1050.1, 1050.6))[0], E.PASS)
    def test_gap_0_501_is_out(self): self.assertEqual(self.ref(with_row(hole(drive()[2], 1050.1, 1050.7), 1050.601))[0], E.OUT)
    def test_late_start_0_7_is_out(self): T = drive()[2]; self.assertEqual(self.ref(T[T[:, 0] > A0+.65])[0], E.OUT)
    def test_early_end_0_7_is_out(self): T = drive()[2]; self.assertEqual(self.ref(T[T[:, 0] < B0-.65])[0], E.OUT)
    def test_short_uncovered_edge_needs_a_person(self): T = drive()[2]; self.assertEqual(self.ref(T[T[:, 0] < B0-.25])[0], E.ASK)
    def test_gap_across_the_start_is_out(self): self.assertEqual(self.ref(hole(drive()[2], A0-.6, A0+.1))[0], E.OUT)
    def test_gap_outside_the_drive_does_not_matter(self): self.assertEqual(self.ref(hole(drive()[2], A0-1.5, A0-.5))[0], E.PASS)
    def test_nan_rows_0_7_are_a_gap(self): T = drive()[2]; T[(T[:, 0] > 1050.15) & (T[:, 0] < 1050.75), 3] = np.nan; self.assertEqual(self.ref(T)[0], E.OUT)
    def test_one_nan_row_needs_a_person(self): T = drive()[2]; T[500, 1] = np.nan; self.assertEqual(self.ref(T)[0], E.ASK)
    def test_nan_time_needs_a_person(self): T = drive()[2]; T[500, 0] = np.nan; self.assertEqual(self.ref(T)[0], E.ASK)
    def test_times_out_of_order_need_a_person(self): T = drive()[2]; T[[500, 501]] = T[[501, 500]]; self.assertEqual(self.ref(T)[0], E.ASK)
    def test_repeated_time_needs_a_person(self): T = drive()[2]; T[501, 0] = T[500, 0]; self.assertEqual(self.ref(T)[0], E.ASK)
    def test_wrapped_yaw_needs_a_person(self): T = drive()[2]; T[500:, 3] += 2*np.pi; self.assertEqual(self.ref(T)[0], E.ASK)
    def test_no_reference_file_is_not_a_pass(self): self.assertEqual(self.ref(None), (E.ASK, E.ASK))
    def test_empty_reference_is_out(self): self.assertEqual(self.ref(drive()[2][:0])[0], E.OUT)
class Logs(unittest.TestCase):
    def log(self, item, **k): U, X, T = drive(); r = E.check(U, X, T, {**OK, **k}); return st(r, item), r['verdict']
    def test_no_log_at_all_is_not_a_pass(self): U, X, T = drive(); r = E.check(U, X, T, {}); self.assertEqual((r['verdict'], st(r, E.DONE), st(r, E.CLOCK), st(r, E.DATE)), (E.ASK,)*4)
    def test_clock_error_8_53_ms_is_out(self): self.assertEqual(self.log(E.CLOCK, line_error_ns=8530320), (E.OUT, E.OUT))
    def test_clock_error_5_ms_passes(self): self.assertEqual(self.log(E.CLOCK, line_error_ns=5_000_000)[0], E.PASS)
    def test_unknown_clock_error_is_not_a_pass(self): self.assertEqual(self.log(E.CLOCK, line_error_ns=None), (E.ASK, E.ASK))
    def test_nan_clock_error_is_not_a_pass(self): self.assertEqual(self.log(E.CLOCK, line_error_ns=float('nan'))[0], E.ASK)
    def test_wall_step_is_out(self): self.assertEqual(self.log(E.CLOCK, wall_step_ns=5_000_001)[0], E.OUT)
    def test_unknown_wall_step_is_not_a_pass(self): self.assertEqual(self.log(E.CLOCK, wall_step_ns=None)[0], E.ASK)
    def test_stopped_half_way_is_out_even_with_a_completion_record(self): self.assertEqual(self.log(E.DONE, segments_done=15, segments_planned=32)[0], E.OUT)
    def test_all_segments_but_no_completion_record_needs_a_person(self): self.assertEqual(self.log(E.DONE, route_complete=None)[0], E.ASK)
    def test_rf_not_finished_needs_a_person(self): self.assertEqual(self.log(E.DONE, rf_complete=False)[0], E.ASK)
    def test_drive_before_the_rules_is_out(self): self.assertEqual(self.log(E.DATE, started='2026-12-24T16:16:38+00:00')[0], E.OUT)
    def test_drive_just_after_the_rules_passes(self): self.assertEqual(self.log(E.DATE, started='2026-12-28T19:16:31+09:00')[0], E.PASS)
    def test_time_without_zone_is_not_a_pass(self): self.assertEqual(self.log(E.DATE, started='2026-12-30T10:00:00')[0], E.ASK)
    def test_person_can_clear_a_range_note_but_not_a_missing_clock(self):
        U, X, T = drive(); X[5, 2] = 20.; by = {k: dict(by='MSK', reason='x') for k in (E.RANGE, E.CLOCK)}
        self.assertEqual(E.check(U, X, T, {**OK, 'confirmed': by})['verdict'], E.PASS); self.assertEqual(E.check(U, X, T, {**OK, 'line_error_ns': None, 'confirmed': by})['verdict'], E.ASK)
    def test_person_cannot_clear_an_exclusion(self): U, X, T = drive(); by = {E.REF: dict(by='MSK', reason='x')}; self.assertEqual(E.check(U, X, hole(T, 1050.1, 1050.8), {**OK, 'confirmed': by})['verdict'], E.OUT)
class RangeAndState(unittest.TestCase):
    def test_range_outside_needs_a_person(self):
        for v in (.5, 15., -1., 300.): U, X, T = drive(); X[5, 2] = v; r = E.check(U, X, T, OK); self.assertEqual((st(r, E.RANGE), r['verdict']), (E.ASK, E.ASK), v)
    def test_missing_range_is_normal(self): U, X, T = drive(); X[::2, 2] = np.nan; self.assertEqual(st(E.check(U, X, T, OK), E.RANGE), E.PASS)
    def test_infinite_range_needs_a_person(self): U, X, T = drive(); X[5, 2] = np.inf; self.assertEqual(st(E.check(U, X, T, OK), E.RANGE), E.ASK)
    def test_rf_times_out_of_order_need_a_person(self): U, X, T = drive(); X[[5, 6]] = X[[6, 5]]; self.assertEqual(E.check(U, X, T, OK)['verdict'], E.ASK)
    def test_state_older_than_1_s_needs_a_person(self): U, X, T = drive(); U = U[(U[:, 0] < 1050.05) | (U[:, 0] > 1051.2)]; self.assertEqual(st(E.check(U, X, T, OK), E.STATE), E.ASK)
    def test_imu_gap_over_0_2_needs_a_person(self): U, X, T = drive(); U = U[(U[:, 0] < 1050.05) | (U[:, 0] > 1050.3)]; self.assertEqual(st(E.check(U, X, T, OK), E.STATE), E.ASK)
    def test_imu_ends_before_the_drive(self): U, X, T = drive(); self.assertEqual(st(E.check(U[U[:, 0] < B0-1.5], X, T, OK), E.STATE), E.ASK)
    def test_nan_gyro_needs_a_person(self): U, X, T = drive(); U[500, 2] = np.nan; self.assertEqual(st(E.check(U, X, T, OK), E.STATE), E.ASK)
class Files(unittest.TestCase):
    def test_log_from_run_folder(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); c = d/'collection/capture'; (c/'rf_stream/route_001').mkdir(parents=True)
            (d/'RESULT.json').write_text(json.dumps(dict(started_utc='2026-12-30T01:00:00+00:00', segment_count=25, route_complete=True, rf_stream=dict(rf_complete=True)))); (c/'route_completion.json').write_text(json.dumps(dict(station_index=25)))
            (c/'rf_stream/route_001/clock_fit.json').write_text(json.dumps(dict(line_error_ns=1, wall_step_ns=2)))
            U, X, T = drive(); self.assertEqual(E.check(U, X, T, E.log_from_run(d))['verdict'], E.PASS)
            (c/'rf_stream/route_001/clock_fit.json').unlink(); self.assertEqual(E.check(U, X, T, E.log_from_run(d))['verdict'], E.ASK)
class Gate(unittest.TestCase):
    """needs the working copy of the measured drives and of the filter"""
    @classmethod
    def setUpClass(c):
        import score1s as S
        c.S = S; p = '/home/user/w/c6x/inputs_r30/c2a_rf.npz'
        with np.load(p, allow_pickle=False) as f: c.d = {k: f[k] for k in ('U', 'X', 'Tr')}
        T = c.d['Tr']; X = c.d['X']; c.t0 = max(X[0, 0], T[0, 0])-.5; a = c.t0+300+.15; c.cut = T[(T[:, 0] < a) | (T[:, 0] > a+.6)]; g = np.diff(c.cut[:, 0]).max(); assert .6 < g < .85, g
    def test_scorer_alone_does_not_see_the_gap(self):
        U, T = self.d['U'], self.cut; U = U[U[:, 0] >= self.t0]; t1 = self.d['X'][-1, 0]; _, n = self.S.grid_score(U, T, np.zeros((len(U), 3, 1, 1)), self.t0, t1); self.assertEqual(n['no_reference'], 0)
    def one(self, T, log):
        with tempfile.TemporaryDirectory() as d:
            np.savez(d+'/x.npz', U=self.d['U'], X=self.d['X'], Tr=T); Path(d+'/log.json').write_text(json.dumps(log)); r = subprocess.run([sys.executable, self.S.__file__, 'one', d+'/x.npz', d+'/log.json'], capture_output=True, text=True, env=os.environ); return r.returncode, r.stdout
    def test_one_blocks_the_gap(self): c, o = self.one(self.cut, OK); self.assertNotEqual(c, 0); self.assertNotIn('1s', o); self.assertIn(E.OUT, o)
    def test_one_blocks_a_missing_log(self): c, o = self.one(self.d['Tr'], {}); self.assertNotEqual(c, 0); self.assertNotIn('1s', o)
    def test_one_scores_when_eligible(self): c, o = self.one(self.d['Tr'], OK); self.assertEqual(c, 0, o); self.assertIn('DR+range+s 1s', o)
if __name__ == '__main__': unittest.main(verbosity=2)
