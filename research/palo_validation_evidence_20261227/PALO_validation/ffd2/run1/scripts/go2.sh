cd /d/SLAM_bot/PALO_validation/ffd2/run1; export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1; PY=../../stage0/venv/Scripts/python.exe
st() { local c=$1 n=$2; shift 2; PALO_COND=$c bash scripts/step.sh ${n}_$c $PY -B "$@" || { echo "FAIL $n $c"; exit 1; }; }
for c in A B C A_mc B_mc C_mc; do cp out/f0.csv $c/out/; done
st A select scripts/select_terms.py; st A gobs scripts/holdout.py obs; st A filter scripts/holdout.py filter; st A cmp scripts/cmpA.py
cat log/cmp_A.txt
for c in B A_mc B_mc; do cp A/out/picked_levels.json $c/out/; done
st C select scripts/select_terms.py; cp C/out/picked_levels.json C_mc/out/; cat C/out/picked_levels.json
for c in B C A_mc B_mc C_mc; do st $c gobs scripts/holdout.py obs; done
for c in B C A_mc B_mc C_mc; do st $c filter scripts/holdout.py filter; done
echo ALLDONE
