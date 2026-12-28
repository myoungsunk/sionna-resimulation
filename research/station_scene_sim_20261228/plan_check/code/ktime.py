import sys, time, os; sys.path.insert(0, '/mnt/project-files/sparse_calibration_20261224/code'); os.environ['C6'] = os.path.expanduser('~/w/s/c6/research/awpl_c6_range_error_20261217')
from other_drives import *
kern._IN['Zigzag'] = load('Zigzag', 'data'); D = Data(); t = time.time(); c = calibrate(range(22), D); print('calib', time.time()-t); cf = [kern.cfg(c)]*24
U, X, T = kern._IN['Zigzag']; print(len(U), len(X)); t = time.time(); o = kern.run('Zigzag', cf); print('24 cfg x20 seeds', time.time()-t, np.median(o['head'][0]))
for n, s in SRC.items():
    u, x, tr = load(n.split('@')[0], 'data') if '@' not in n else load('Loop', 'data'); print(n, len(u), len(x), round(x[-1, 0]-x[0, 0]), 's', np.isfinite(x[:, 1]).sum(), 'dx', (np.interp(x[:, 0], tr[:, 0], tr[:, 1])-kern.AX).min().round(2), (np.interp(x[:, 0], tr[:, 0], tr[:, 1])-kern.AX).max().round(2))
