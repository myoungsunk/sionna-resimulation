cd /home/user/w; . venv/bin/activate; K=""; for d in Loop B b_seam055 c2a c2s Zigzag c2orig c2t; do K="$K b6_${d}_0.02_A"; done; R="python -W ignore job/rtrun.py"
($R corridor body-2 $K; $R corridor body2 $K) & ($R corridor body-1 $K; $R office none of_) & $R corridor body1 $K & wait
echo x > res/rt3.done
