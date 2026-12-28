cd /home/user/w/v2; J=job; L=res
for x in b0judge b0post b1 b1init b1full; do python $J/$x.py > $L/$x.log 2>&1; echo $x $?; done
python $J/b1post.py > $L/b1post.log 2>&1; python $J/b1ref.py > $L/b1ref.log 2>&1; echo b1ref $?
cp ../res/b3_sweep.npz $L/; for x in b3 a2 a3 a3judge a146 b2 j2 b0v; do python $J/$x.py > $L/$x.log 2>&1; echo $x $?; done
