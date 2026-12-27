F=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206
MY=$(ls -d ~/audit49j.*/home | head -1); ls -d $MY/prep_r49j/w/host_only || MY=$HOME
echo "prep home: $MY"
HOME=$MY bash $F/DRAW_ROUTE_PIECE07_20261225/vpiece.sh r49j piece_10 piece_07 trip_07 > $F/FREE_ROUTE_R49J_AUDIT_20261225/vpiece.txt 2>&1; echo rc=$?
