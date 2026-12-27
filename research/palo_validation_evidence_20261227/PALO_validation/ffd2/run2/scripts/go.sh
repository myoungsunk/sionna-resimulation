cd /d/SLAM_bot/PALO_validation/ffd2/run2; export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1; PY=../../stage0/venv/Scripts/python.exe; export PALO_BANK=new
st() { local c=$1 n=$2; shift 2; PALO_COND=$c bash scripts/step.sh ${n}_$c $PY -B "$@" || { echo "FAIL $n $c"; cat log/${n}_$c.txt | tail -20; exit 1; }; }
for c in B D E D_mc E_mc; do mkdir -p $c/out $c/cache; cp ../run1/out/f0.csv ../../stage4/gen/out/meas_txn.csv $c/out/; done; for c in B D D_mc; do cp ../run1/A/out/picked_levels.json $c/out/; done
st D obs scripts/obs.py; cat log/obs_D.txt; st D sym scripts/sym.py; cat log/sym_D.txt
st B gobs scripts/holdout.py obs; st B filter scripts/holdout.py filter; st B cmp scripts/cmpB.py; cat log/cmp_B.txt
st E select scripts/select_terms.py; cp E/out/picked_levels.json E_mc/out/; cat E/out/picked_levels.json; echo
for c in D E D_mc E_mc; do st $c gobs scripts/holdout.py obs; st $c filter scripts/holdout.py filter; done
st D g7 scripts/g7.py; cat log/g7_D.txt; echo ALLDONE
