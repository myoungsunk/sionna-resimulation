cd /d/SLAM_bot/PALO_validation/ffd2/run1; export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1; PY=../../stage0/venv/Scripts/python.exe
for b in old new; do PALO_BANK=$b bash scripts/step.sh obs_$b $PY -B scripts/obs.py || exit 1; done
PALO_COND=A PALO_BANK=old bash scripts/step.sh repro $PY -B scripts/repro.py
bash scripts/step.sh sha_rt1 $PY -B ../../stage2/post/scripts/sha_inputs.py rt1
bash scripts/step.sh sha_loop bash -c 'cd ../../stage2/loop_rt/trace && sha256sum -c --quiet LOCAL_SHA256SUMS && echo ok $(wc -l < LOCAL_SHA256SUMS)'
tail -45 log/repro.txt; cat log/steps.txt log/obs_*.txt log/sha*.txt
