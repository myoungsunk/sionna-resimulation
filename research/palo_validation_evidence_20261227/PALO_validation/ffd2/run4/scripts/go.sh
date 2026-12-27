cd /d/SLAM_bot/PALO_validation/ffd2/run4; export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1; PY=../../stage0/venv/Scripts/python.exe
st() { local c=$1 n=$2; shift 2; PALO_COND=$c bash scripts/step.sh ${n}_$c $PY -B "$@" || { echo "FAIL $n $c"; cat log/${n}_$c.txt | tail -20; exit 1; }; }
for c in F H I Y H_mc I_mc Y_mc; do mkdir -p $c/out $c/cache; cp ../run1/out/f0.csv ../../stage4/gen/out/meas_txn.csv $c/out/; done; for c in F H Y H_mc Y_mc; do cp ../run1/A/out/picked_levels.json $c/out/; done
export PALO_BANK=newH; st H obs scripts/obs.py; cat log/obs_H.txt; export PALO_BANK=oldH; st Y obs scripts/obs.py; cat log/obs_Y.txt
export PALO_BANK=new; st H ports scripts/ports.py; cat log/ports_H.txt; st H sym scripts/sym.py; cat log/sym_H.txt
st F gobs scripts/holdout.py obs; st F filter scripts/holdout.py filter; st F cmp scripts/cmpF.py; cat log/cmp_F.txt
st I select scripts/select_terms.py; cp I/out/picked_levels.json I_mc/out/; cat I/out/picked_levels.json; echo
for c in H I Y H_mc I_mc Y_mc; do st $c gobs scripts/holdout.py obs; st $c filter scripts/holdout.py filter; done
st H g7 scripts/g7.py; cat log/g7_H.txt; echo ALLDONE
