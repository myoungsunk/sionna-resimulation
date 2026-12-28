cd /home/user/w; . venv/bin/activate; R="python -W ignore job/rtrun.py"
$R office none b4_
$R corridor none b2_
(for v in Loop B; do $R corridor none b6_${v}_0.02; done) & (for v in b_seam055 c2a c2s; do $R corridor none b6_${v}_0.02; done) & (for v in Zigzag c2orig c2t; do $R corridor none b6_${v}_0.02; done; for d in Loop B b_seam055 c2a c2s Zigzag c2orig c2t; do $R corridor none b6_${d}_0.1 b6_${d}_0.3 b6_${d}_0.5; done) & wait
echo PART1 > res/rt1.done
