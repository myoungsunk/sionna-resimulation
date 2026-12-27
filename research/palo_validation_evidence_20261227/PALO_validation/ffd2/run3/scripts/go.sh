cd /d/SLAM_bot/PALO_validation/ffd2/run3; export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1; PY=../../stage0/venv/Scripts/python.exe
st() { local c=$1 n=$2; shift 2; PALO_COND=$c bash scripts/step.sh ${n}_$c $PY -B "$@" || { echo "FAIL $n $c"; cat log/${n}_$c.txt | tail -20; exit 1; }; }
for c in D F G X F_mc G_mc X_mc; do mkdir -p $c/out $c/cache; cp ../run1/out/f0.csv ../../stage4/gen/out/meas_txn.csv $c/out/; done; for c in D F X F_mc X_mc; do cp ../run1/A/out/picked_levels.json $c/out/; done
export PALO_BANK=newF; st F obs scripts/obs.py; cat log/obs_F.txt; export PALO_BANK=oldF; st X obs scripts/obs.py; cat log/obs_X.txt
export PALO_BANK=new; st F sym scripts/sym.py; cat log/sym_F.txt
st D gobs scripts/holdout.py obs; st D filter scripts/holdout.py filter; st D cmp scripts/cmpD.py; cat log/cmp_D.txt
st G select scripts/select_terms.py; cp G/out/picked_levels.json G_mc/out/; cat G/out/picked_levels.json; echo
for c in F G X F_mc G_mc X_mc; do st $c gobs scripts/holdout.py obs; st $c filter scripts/holdout.py filter; done
st F g7 scripts/g7.py; cat log/g7_F.txt; echo ALLDONE
