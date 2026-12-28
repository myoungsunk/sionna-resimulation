import sys; sys.path.insert(0,'/mnt/project-files/kappa_fixed_paper_20261228/code'); sys.argv=['x','rt']
import run as K; from kapset import *
o=pd.read_csv('/mnt/project-files/kappa_fixed_paper_20261228/results/rt_all.csv.gz',keep_default_na=False)
for d in('Loop','Zigzag'):
    r=pd.DataFrame(K.rt((d,0))); r=r[(r.set=='nominal22')|r.set.isin(['H0','H1'])]; m=r.merge(o[(o.drive==d)&(o.noise.astype(int)==0)],on=['set','arm','stations'],suffixes=('','_o')); print(m[['drive','set','arm','head','head_o','xy','xy_o','ks','kr']].to_string())
D=Data(); c=calibrate(range(22),D); print(c['b0'],c['b1'],c['vr'],c['vs'],c['kr'],c['ks'],c['sig']); print(fit_s(D,range(22),'visit'),fit_r(range(22),c['b0'],c['b1']))
