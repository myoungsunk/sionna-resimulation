while pgrep -f run2.sh >/dev/null; do sleep 2; done
# printed output of the FIRST version of the scripts (never saved then); their csv files go to a scratch folder
mkdir -p /home/user/w/old1/res; cp -r /home/user/w/job /home/user/w/old1/; cp /home/user/w/res/* /home/user/w/old1/res/ 2>/dev/null; cd /home/user/w/old1
sed -i "s#/home/user/w/res#/home/user/w/old1/res#g; s#/home/user/w/job#/home/user/w/old1/job#g" job/*.py; . /home/user/w/venv/bin/activate; export PYTHONWARNINGS=ignore; mkdir -p log
for x in b0post b1 b1init b1full b1post b1ref b4 b4c b5rank; do python job/$x.py > log/$x.txt 2>&1; echo old $x $?; done
