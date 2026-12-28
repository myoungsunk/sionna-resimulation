while pgrep -f run2.sh >/dev/null; do sleep 2; done
. /home/user/w/venv/bin/activate; export PYTHONWARNINGS=ignore; bash /home/user/w/v2/kf_run.sh
cd /home/user/w/v2/scene/code; python sim.py z180_k100 rt,angle 0 20 > ../results/log_z180_k100.txt 2>&1; echo scene z180_k100 $?
for t in z180_k70 z223_k70 z223_k100 z223_k125 z273_k70 z273_k100 z273_k125; do python sim.py $t rt,angle,place 0 20 > ../results/log_$t.txt 2>&1; echo scene $t $?; done
