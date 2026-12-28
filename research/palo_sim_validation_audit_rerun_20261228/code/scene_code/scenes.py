"""Scene list and folders. tag = z<anchor height cm>_k<range x100>"""
from pathlib import Path
W = Path('/home/user/w/v2/scene'); OUT = W; RTO = Path('/mnt/project-files/station_scene_sim_20261228'); SCN = W/'scn'; TAGZ = .232; H0 = 1.568; C6SRC = Path('/home/user/w/research')/'awpl_c6_range_error_20261217'
SC = {f'z{round(z*100)}_k{round(k*100)}': (z, k) for z, k in ((1.8, 1.), (1.8, .7), (2.23, .7), (2.23, 1.), (2.23, 1.25), (2.73, .7), (2.73, 1.), (2.73, 1.25))}
BASE = 'z180_k100'; DRV = ['Loop', 'B', 'b_seam055', 'c2a', 'c2s', 'Zigzag', 'c2orig', 'c2t']; TOUCHED = ['B', 'c2s', 'Zigzag']; CONDS = ('rt', 'angle', 'place'); SEED = 20261228
