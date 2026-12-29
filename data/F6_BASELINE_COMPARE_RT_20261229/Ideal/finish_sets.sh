set -eu
case "$1" in
   P3) bash export.sh . P3 BC ;;
   P2) bash export.sh . P2a BC; bash export.sh . P2b BC ;;
   P1) bash export.sh /ideal P1 BC
       cd ../ideal_bc
       seq 0 5 | xargs -P 6 -n1 bash -c 'bash copol.sh 6 "$0" >logs/co$0.log 2>&1'
       cd ../ext_f6
       bash export.sh /ideal P1 CO ;;
   Office) bash export.sh /office Office BC ;;
   P1_1GHz) bash export.sh /wide P1_1GHz A;bash export.sh /wide P1_1GHz BC ;;
   *) exit 2 ;;
esac
echo "PACKED $1"
