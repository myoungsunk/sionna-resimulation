cd "$(dirname "$0")"; . ./env.sh
for v in oldphys newphys; do ( python -B code/ffd_grid.py build $v; echo "build $v exit $?"; python -B code/ffd_grid.py check $v; echo "check $v exit $?" ) > logs/grid_$v.txt 2>&1 & done
( python -B code/ffd_grid.py check pub; echo "check pub exit $?" ) > logs/grid_pub.txt 2>&1 & wait
