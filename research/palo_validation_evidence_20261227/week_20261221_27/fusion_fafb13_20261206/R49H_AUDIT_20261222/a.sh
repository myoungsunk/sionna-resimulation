B=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128; W=$B/fusion_fafb13_20261206; G=$W/R49H_LINE_END_TAPER_WORK_20261222
C=$B/candidate_fafb13_fusion_c7_07_r49h; E=$B/candidate_fafb13_fusion_c7_07_r49g
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
date
T=$(mktemp -d $HOME/audit49h.XXXX); echo $T; mkdir -p $T/fus/w/results $T/ev
R=$T/fus/w; cp $G/*.py $G/*.sh $R/
for d in $W/*; do n=$(basename $d); [ "$n" = R49H_LINE_END_TAPER_WORK_20261222 ] || ln -s $d $T/fus/$n; done
sed -i "s#F=\$(cd \"\$W/../..\" && pwd)#F=$B#" $R/*.sh
sed -i "s#/tmp/pai49h#$T/pai49h#g; s#cd /tmp#cd $T#" $R/postarm49h.sh
grep -n "HOME\|/tmp" $R/*.sh | cut -c1-160 | head -20
echo == hashes
cd $C && echo cand_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK'); cd $C/kit && echo kit_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK'); cd $G && echo work_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK'); cd $E && echo r49g_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK')
echo == new test; cat $R/one49h.sh | head -12 | cut -c1-200; bash $R/one49h.sh r49h; bash $R/one49h.sh r49g; grep -h "^Ran \|^OK\|^FAILED" $R/results/test_c7_07_r49h_on_*.log
echo == focused; CAND=r49h bash $R/focused49h.sh 2>&1 | tail -30
echo == anchor; bash $R/anchor49h.sh r49h 2>&1 | tail -6 | cut -c1-200
echo == staged
H=$HOME/prep_r31c/w; cd $T
python3 -IB $C/tools/prepare_staged_current.py --diagnostic-zip $C/kit/base/source/staged_inputs.zip --baseline $H/test_config --driver-prefix $H/identity_only --driver-sha256 780707c5fe6f53f1294c972283735a9d02d26aab3f21c6598d73672d7460e2b0 --output $T/prepared > ev/s.log 2>&1; echo staged $?; tail -n 1 ev/s.log | cut -c1-200
python3 -IB $W/DRIVE_FIX_R32D_20261215/validate17.py $C $T/prepared $T/ev > ev/v.log 2>&1; echo v17 $?; grep -c " 0 \[" ev/v.log; grep -v " 0 \[" ev/v.log | head -5
echo == postarm; bash $R/postarm49h.sh 2>&1 | tail -8 | cut -c1-200
find $C $G $E -name __pycache__; date; echo ALLDONE
