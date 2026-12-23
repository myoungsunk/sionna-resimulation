# _upload의 커밋 b681987에서 palo_validation만 줄 끝 변환 없이 추출한다. 네트워크 금지, _upload 색인 미사용.
set -eu; P=/d/SLAM_bot/PALO_validation; K=$P/stage4/kitcheck; S=research/palo_validation_20261222
export GIT_NO_LAZY_FETCH=1 GIT_LFS_SKIP_SMUDGE=1 GIT_OPTIONAL_LOCKS=0 GIT_INDEX_FILE=$(cygpath -m $K/logs/tmp_index2)
G="git -C $P/_upload -c core.autocrlf=false"
$G read-tree --empty
$G read-tree --prefix=$S/ HEAD:$S
$G checkout-index -a -f --prefix=$(cygpath -m $K/src_V)/
cd $K/src_V; n=0
for f in $(grep -rlZ --include=*.npz --include=*.jsonl '^version https://git-lfs' $S | tr '\0' '\n'); do
  want=$(sed -n 's/^oid sha256://p' $f | tr -d '\r'); cp $P/_upload/$f $f; [ "$(sha256sum $f | cut -d' ' -f1)" = "$want" ]; n=$((n+1)); done
echo "LFS files verified: $n"; find $S -type f | wc -l; rm $K/logs/tmp_index2
