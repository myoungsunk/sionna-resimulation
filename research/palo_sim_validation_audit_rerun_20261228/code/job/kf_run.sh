# paper numbers of the reduced calibration (kappa_fixed_paper_20261228) with the range rule
mkdir -p /home/user/w/v2/kf/code /home/user/w/v2/kf/results; cd /home/user/w/v2/kf/code; cp ../../job/kapset.py ../../job/rt_triplets_confirmed.py .; O=/mnt/project-files/kappa_fixed_paper_20261228/code
sed "s#/mnt/project-files/psi0_cause_20261228/code#/home/user/w/v2/job#" $O/run.py > run.py; sed "s#O='/mnt/project-files/kappa_fixed_paper_20261228/results/'#O='/home/user/w/v2/kf/results/'#" $O/judge.py > judge.py
python run.py real > ../results/real.log 2>&1; echo kf_real $?; python run.py rt > ../results/rt.log 2>&1; echo kf_rt $?; python judge.py > ../results/judge.txt 2>&1; echo kf_judge $?
