# audit re-run: PC only, writes only here
export PYTHONDONTWRITEBYTECODE=1
F=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206
N=$F/FREE_ROUTE_R49J_20261225; O=$F/FREE_ROUTE_R49J_AUDIT_20261225
MY=$(ls -d ~/audit49j.*/home | head -1)
echo "== kit vs my own prepared R49j ($MY)"; diff -rq -x __pycache__ $MY/prep_r49j/prepared/F6_E1_10cm $N/kit/F6_E1_10cm; echo "kit diff rc=$?"
echo "== manifest hash from my own prep"; HOME=$MY python3 -IB $N/pi_manifest_hash.py; echo rc=$?
bash $N/dryrun.sh > $O/dryrun.txt 2>&1; echo dryrun rc=$?
bash $N/dryrun_rf.sh > $O/dryrun_rf.txt 2>&1; echo dryrun_rf rc=$?
norm() { sed -E 's/20[0-9]{6}T[0-9]{6}Z/TS/g' "$1"; }
diff <(norm $N/dryrun.txt) <(norm $O/dryrun.txt) && echo DRYRUN_SAME
diff <(norm $N/dryrun_rf.txt) <(norm $O/dryrun_rf.txt) && echo DRYRUN_RF_SAME
python3 -IB $N/line_limit.py > $O/line_limit.txt 2>&1; echo ll rc=$?; diff $N/line_limit.txt $O/line_limit.txt && echo LL_SAME
find $N -name __pycache__
