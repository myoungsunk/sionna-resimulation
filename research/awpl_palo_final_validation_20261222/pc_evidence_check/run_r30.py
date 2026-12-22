"""Hypothesis test for the Loop Table I reference: run the C2 truth pipeline (mapicp.py + truth.py from
analysis/awpl-meas-ekf-bc2-20261211, unchanged) on R30 b_loop3_rf and compare with Loop.npz Tr."""
import os, sys, pickle
os.environ['BC2_ROOT'] = '/home/user/work/r30root'; os.environ['WORK'] = '/home/user/work/mapicp_r30'
sys.path.insert(0, '.')
import load
from load import scans
run = 'b_loop3_rf'
if not os.path.exists(f'scans_{run}.pkl'): pickle.dump(scans(run), open(f'scans_{run}.pkl', 'wb'))
import mapicp
if not os.path.exists(f'mapicp_{run}.pkl'): mapicp.run(run)
from truth import truth
T, d = truth(run); T.to_csv('truth_b_loop3_rf.csv', index=False); print('delta deg', float(d)*57.29578, len(T))
