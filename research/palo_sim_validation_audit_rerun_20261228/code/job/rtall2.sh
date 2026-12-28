cd /home/user/w; . venv/bin/activate; while [ ! -f res/rt1.done ]; do sleep 2; done
ls tr/rt_none_b2_* >/dev/null && (python -W ignore job/b2.py > res/b2.log 2>&1; echo B2 > res/b2.done)
python - <<'P'
import numpy as np; J=dict(np.load('/home/user/w/tr/poses.npz'))
for k in list(J):
    if k.startswith('b2_'): J['of_'+k[3:]]=J[k]
np.savez('/home/user/w/tr/poses.npz',**J)
P
K=""; for d in Loop B b_seam055 c2a c2s Zigzag c2orig c2t; do K="$K b6_${d}_0.02_A"; done
R="python -W ignore job/rtrun.py"
(python -W ignore job/b6.py speed > res/b6s.log 2>&1; echo S > res/b6s.done) &
$R corridor diff $K; $R corridor body-2 $K; $R corridor body-1 $K
wait
$R corridor body1 $K & $R corridor body2 $K & $R office none of_ & wait
python -W ignore job/b6.py body > res/b6b.log 2>&1; echo B > res/b6b.done
