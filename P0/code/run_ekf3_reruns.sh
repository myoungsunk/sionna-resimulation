# D9 7조건(F0/F1/F2), Huber-only 재실행, H3 noise_pair. 원 실행과 같은 Python 3.10. 쓰기는 P0/runs만.
set -u; export PYTHONIOENCODING=utf8 PYTHONDONTWRITEBYTECODE=1
P="C:/Users/Myoungsun Kim/AppData/Local/Programs/Python/Python310/python.exe"
A=D:/SLAM_bot/artifacts; D=$A/EKF3_P0_VERIFY_20261013_01a132b7/checkout/research/EKF3_INDEPENDENT_20261013/diagnostics
K=D:/SLAM_bot/research/pol_heading_causal_20261221/P0/code; O=D:/SLAM_bot/research/pol_heading_causal_20261221/P0/runs
"$P" -B $K/run_h3_noise_pair.py $A/EKF3_H3_OFFLINE_20261014_01a1380d $O/h3_noise_pair >$O/h3_noise_pair.log 2>&1; echo "h3 exit $?"
"$P" -B $K/run_nogit.py $D/d9_quality_aware_fusion.py --out $O/d9_7case --d7 $A/EKF3_D6_D9_PARITY_FIX/D7_FULL --d8 $A/EKF3_D6_D9_PARITY_FIX/D8_FULL --seeds 0 --levels 1 --conditions noise_pair --methods F0_ORIGINAL F1_UT F2_BIAS4 >$O/d9_7case.log 2>&1; echo "d9 exit $?"
"$P" -B $K/run_nogit.py $D/robust_fusion/followup/rf_components.py --inputs $A/EKF3_ROBUST_FUSION_20261013/M0 --structure $A/EKF3_ROBUST_FUSION_20261013/STRUCTURE --reference $D/robust_fusion/results/NOISE_PAIR_ABLATION_20261013 --out $O/huber_rf_full >$O/huber_rf_full.log 2>&1; echo "huber exit $?"
