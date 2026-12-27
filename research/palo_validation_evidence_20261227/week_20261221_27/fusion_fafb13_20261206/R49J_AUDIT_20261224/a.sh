# R49j audit re-run (audit side chat). Scripts of the fix session's work folder run on a copy; sealed folders are only read.
B=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128; W=$B/fusion_fafb13_20261206; G=$W/R49J_FREE_REAIM_WORK_20261224; AU=$W/R49J_AUDIT_20261224
C=$B/candidate_fafb13_fusion_c7_07_r49j; E=$B/candidate_fafb13_fusion_c7_07_r49i; V=$B/dev_template/F6_E1_10cm/vendor/candidate/runtime
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
date; uptime; T=$(mktemp -d $HOME/audit49j.XXXX); echo $T; mkdir -p $T/fus/w/results $T/home; R=$T/fus/w; cp $G/*.py $G/*.sh $R/
for d in $W/*; do n=$(basename $d); [ "$n" = R49J_FREE_REAIM_WORK_20261224 ] || ln -s $d $T/fus/$n; done
ln -s $HOME/prep_r49i $T/home/prep_r49i
sed -i "s#F=\$(cd \"\$W/../..\" && pwd)#F=$B#; s#R=\$(cd \"\$W/../..\" && pwd)#R=$B#; s#F=\$(dirname \"\$B\")#F=$B#; s#ROOT=\$(cd \"\$(dirname \"\$0\")/../../..\" && pwd)#ROOT=$(dirname $B)#" $R/*.sh
grep -c "$B" $R/one49j.sh $R/vreaim.sh $R/prep49j.sh $R/postarm49j.sh $R/same_routes.sh
export HOME=$T/home
echo == hashes
for d in $C $C/kit $G $E $W/DRAW_ROUTE_STUCK_20261224; do (cd $d && echo "$(basename $d) bad $(sha256sum -c SHA256SUMS 2>&1| grep -vc ': OK')"); done
echo == new test; bash $R/one49j.sh r49j 12; bash $R/one49j.sh r49i 6
echo == prep; bash $R/prep49j.sh r49j 2>&1 | tail -30
echo == focused; CAND=r49j bash $R/focused49j.sh 2>&1 | tail -30
echo == anchor; bash $R/anchor49j.sh r49j 2>&1 | tail -3 | cut -c1-200
echo == postarm; bash $R/postarm49j.sh 2>&1 | tail -4 | cut -c1-300
echo == replay mine 1222 r49j vs R49I audit
A=$C/kit/runtime/F6_E1_10cm
(cd /; PYTHONPATH=$A:$V python3 -B -c "import sweep,sys,runpy; sweep.__path__.insert(0,sys.argv.pop(1)); sys.argv.pop(0); runpy.run_path(sys.argv[0], run_name='__main__')" "$A/vendor/candidate/runtime/sweep" "$AU/replay_audit.py" "$W/R49G_FIELD_20261222/x" "$AU/replay_r49j.json"; echo "rc $?")
cmp $AU/replay_r49j.json $W/R49I_AUDIT_20261224/replay_r49i.json && echo REPLAY_SAME_AS_R49I_AUDIT
echo == replay theirs; bash $R/replay49j.sh 2>&1 | tail -8
echo == same routes; bash $R/same_routes.sh 2>&1 | tail -22
echo == rf
for k in r49i r49j; do echo "-- $k"; python3 -IB $R/rf_table.py $B/candidate_fafb13_fusion_c7_07_$k/kit/runtime/F6_E1_10cm/vendor/mode6_host check $W/R49H_FIELD_20261222/tars/run_bl006_full.tar.gz $W/R48B_FIELD_20261217/tars/run_bl48b1_full.tar.gz $W/R49I_FIELD_20261224/run_rt16.tar.gz 2>&1 | cut -c1-400; done
echo == vreaim; date
mkdir -p $T/keep; export KEEP=$T/keep
JOBS=4 bash $R/vreaim.sh r49j no_miss line_end mid_line turn back small_need two turn_then_line too_far wall many last_point point_4 total_11 no_flag no_flag_no_miss nudge nudge_aim nudge_twice nudge_out nudge_wall nudge_stuck nudge_total plain_nudge side side_run side_out side_wall side_total plain_side 2>&1 | sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/<a>/g' > $AU/vreaim_r49j.txt; wc -l $AU/vreaim_r49j.txt
unset KEEP; JOBS=4 bash $R/vreaim.sh r49i no_flag no_flag_no_miss line_end plain_nudge plain_side 2>&1 | sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/<a>/g' > $AU/vreaim_r49i.txt
find $C $G $E -name __pycache__; date; echo ALLDONE
