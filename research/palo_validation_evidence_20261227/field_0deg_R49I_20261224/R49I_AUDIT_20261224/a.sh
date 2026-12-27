B=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128; W=$B/fusion_fafb13_20261206; G=$W/R49I_GC_BEFORE_ARM_WORK_20261224; AU=$W/R49I_AUDIT_20261224
C=$B/candidate_fafb13_fusion_c7_07_r49i; E=$B/candidate_fafb13_fusion_c7_07_r49h; V=$B/dev_template/F6_E1_10cm/vendor/candidate/runtime
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
date; T=$(mktemp -d $HOME/audit49i.XXXX); echo $T; mkdir -p $T/fus/w/results $T/ev; R=$T/fus/w; cp $G/*.py $G/*.sh $R/
for d in $W/*; do n=$(basename $d); [ "$n" = R49I_GC_BEFORE_ARM_WORK_20261224 ] || ln -s $d $T/fus/$n; done
sed -i "s#F=\$(cd \"\$W/../..\" && pwd)#F=$B#; s#R=\$(cd \"\$W/../..\" && pwd)#R=$B#" $R/*.sh
echo == hashes
cd $C && echo cand_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK'); cd $C/kit && echo kit_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK'); cd $G && echo work_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK'); cd $E && echo r49h_bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK')
echo == new test; bash $R/one49i.sh r49i; bash $R/one49i.sh r49h
echo == focused; CAND=r49i bash $R/focused49i.sh 2>&1 | tail -24
echo == anchor; bash $R/anchor49i.sh r49i 2>&1 | tail -3 | cut -c1-200
echo == replay r49h vs r49i
run() { A=$B/candidate_fafb13_fusion_c7_07_$1/kit/runtime/F6_E1_10cm
  (cd /; PYTHONPATH=$A:$V python3 -B -c "import sweep,sys,runpy; sweep.__path__.insert(0,sys.argv.pop(1)); sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name='__main__')" "$A/vendor/candidate/runtime/sweep" "$AU/replay_audit.py" "$W/R49G_FIELD_20261222/x" "$AU/replay_$1.json"; echo "$1 rc $?"); }
run r49h & run r49i & wait; cmp $AU/replay_r49h.json $AU/replay_r49i.json && echo REPLAY_BYTES_SAME; cmp $AU/replay_r49h.json $W/R49H_AUDIT_20261222/replay_r49h.json && echo SAME_AS_1222_AUDIT
echo == staged
H=$HOME/prep_r31c/w; cd $T
python3 -IB $C/tools/prepare_staged_current.py --diagnostic-zip $C/kit/base/source/staged_inputs.zip --baseline $H/test_config --driver-prefix $H/identity_only --driver-sha256 780707c5fe6f53f1294c972283735a9d02d26aab3f21c6598d73672d7460e2b0 --output $T/prepared > ev/s.log 2>&1; echo staged $?; tail -n 1 ev/s.log | cut -c1-200
python3 -IB $W/DRIVE_FIX_R32D_20261215/validate17.py $C $T/prepared $T/ev > ev/v.log 2>&1; echo v17 $?; grep -c " 0 \[" ev/v.log; grep -v " 0 \[" ev/v.log | head -5
echo == postarm
source /opt/ros/humble/setup.bash; cd $T
python3 -IB $C/tests/check_post_arm_imports.py --release $C --template $HOME/prep_r49i/w/host_only --output $T/pai 2>&1 | grep -v "^\[INFO\]" | tail -3 | cut -c1-200; echo "rc=${PIPESTATUS[0]}"
echo == gc virtual drive; date
O=$T/gc; mkdir -p $O; cd $O
for c in "r49h " "r49i kit"; do set -- $c; echo "== $1"; timeout 540 python3 -sB "$G/gcprobe.py" "$B/candidate_fafb13_fusion_c7_07_$1" "$HOME/prep_r49i/w/host_only" "$O/$1" 12 $2 2>&1 | grep '^{' | sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/<a>/g' | cut -c1-1500; done
find $C $G $E -name __pycache__; date; echo ALLDONE
