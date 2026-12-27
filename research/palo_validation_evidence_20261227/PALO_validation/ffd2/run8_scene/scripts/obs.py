"""변형 장면의 첫 경로 관측(서버 Docker 안에서 실행). 인자: 변형 trace폴더 작업자수. run4 의 bank.py 와 rtpost.synth 를 그대로 쓰고 뱅크 폴더만 환경변수로 바꾼다. -> cache/obs_<변형>_<old|new>.npz"""
import os, sys; from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.dont_write_bytecode = True; sys.path.insert(0, str(R.parent/'run4/scripts'))
import bank, pandas as pd, numpy as np
from rtpost import synth
for k in bank.DIR: bank.DIR[k] = Path(os.environ['BANK_OLD' if k.startswith('old') else 'BANK_NEW'])
if __name__ == '__main__':
    v, tr, w = sys.argv[1:4]; d = pd.read_csv(R/'code/ALL_POSES.csv', float_precision='round_trip')
    for k, n in (('oldH', 'old'), ('newH', 'new')):
        bank.use(k); bank.verify(k); z = synth(tr, d, tags=[180], workers=int(w)); np.savez_compressed(R/f'cache/obs_{v}_{n}.npz', run=np.array(d.run.tolist(), 'U8'), txn=d.txn.values, t=d.t_mono_s.values, **z); print(v, n, z['s'].shape, pd.Series(z['fail'][:, 0, 3]).value_counts().to_dict(), flush=True)
