import pandas as pd, numpy as np
a = pd.read_csv('../results/gate3_measured.csv'); b = pd.read_csv('/mnt/project-files/kappa_fixed_paper_20261228/results/real_all.csv.gz'); b = b[b.start == 'data'].copy()
b['set'] = b.set.replace({'H0': 'DR', 'H1': 'DR+range'}); b = b[b.arm.isin(['full', 'own', '-'])]; b['stations'] = b.stations.fillna('')
sym = {f'{11-k}-11-{11+k}': f'sym{k}' for k in range(1, 11)}; b['set'] = np.where(b.stations.isin(list(sym)), b.stations.map(sym), b.set); b = b.drop_duplicates(['drive', 'set', 'arm'])
m = a.merge(b, on=['drive', 'set', 'arm'], suffixes=('', '_old')); print(len(a), 'rows new', len(m), 'matched', sorted(set(a.set)-set(m.set))); print('max abs diff head', (m['head']-m.head_old).abs().max(), 'xy', (m.xy-m.xy_old).abs().max(), 'ks', (m.ks-m.ks_old).abs().max(), 'kr', (m.kr-m.kr_old).abs().max())
