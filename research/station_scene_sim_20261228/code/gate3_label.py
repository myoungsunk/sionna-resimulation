"""Label check: a station model of another condition must stop the run."""
import sys; sys.argv = ['sim.py', 'z180_k100', 'rt', '0', '1']; import sim; from sim import *
sim._SW['angle'] = sweepworld('angle'); a, b = fmodel(('rt', 0))[1], fmodel(('angle', 0))[1]
try: fdrive(('c2t', ('angle',), [0], {('angle', 0): (a[0], b[1])})); print('NOT stopped')
except SystemExit as e: print('stopped:', e)
