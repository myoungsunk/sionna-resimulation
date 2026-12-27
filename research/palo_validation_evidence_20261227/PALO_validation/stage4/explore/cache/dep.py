import sys, os
S=set()
def h(e,a):
    if e=='open' and isinstance(a[0],str): S.add(os.path.realpath(a[0]))
sys.addaudithook(h); sys.path.insert(0, os.getcwd()); import explore as X
X.init(); X.observe('Loop',0,'c',0,True,22.5); [X.rawpower(r,0) for r in X.ROUTES]; [X.meas(r) for r in X.ROUTES]
print('\n'.join(sorted(s for s in S if 'SLAM_bot' in s and 'pylib' not in s and 'venv' not in s)))
