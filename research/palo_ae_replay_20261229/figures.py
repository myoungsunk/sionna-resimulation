from pathlib import Path
import numpy as np,pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
out=Path(__file__).resolve().parent/'results'
d=pd.read_csv(out/'paired_drives.csv')
d=d[d.metric=='heading_deg']
names=list(d.drive.unique())
a=d.pivot(index='drive',columns='contrast',values='paired').loc[names]
p=pd.read_csv(out/'rf_prediction.csv').pivot(index='drive',columns='arm',values='rmse_s').loc[names]
mpl.rcParams.update({'font.size':8.3,'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.55,'text.color':'#193448','axes.labelcolor':'#193448','axes.edgecolor':'#788899','xtick.color':'#193448','ytick.color':'#193448','xtick.major.size':2,'ytick.major.size':0,'legend.frameon':False})
teal='#007969';slate='#225599';amber='#b24a17';blue='#1b426e'
def base(ax):
 ax.set_yticks(range(8),[i if i!='B' else 'B (log)' for i in names])
 ax.set_ylim(7.6,-.58)
 ax.grid(axis='x',color='#dbe3ea',lw=.45)
 ax.set_axisbelow(True)
def save(fig,name):
 for typ in ['pdf','png']:fig.savefig(out/(name+'.'+typ),bbox_inches='tight',pad_inches=.025,dpi=300)
 plt.close(fig)
fig,ax=plt.subplots(figsize=(5.95,2.68));base(ax)
ax.axvline(0,color=blue,lw=.8)
for col,c,mark,shift,lab in [('C-E',teal,'o',-.11,'C minus E'),('D-E',slate,'s',.11,'D minus E')]:
 vals=a[col].values
 for i,v in enumerate(vals):ax.plot([0,v],[i+shift]*2,lw=.98,color=c if v>0 else amber)
 ax.scatter(vals,np.arange(8)+shift,s=18,marker=mark,edgecolors='none',facecolors=[c if v>0 else amber for v in vals],label=lab,zorder=3)
ax.set(xlim=(-1.6,11.4),xlabel='Paired reduction in heading RMSE (deg)')
ax.set_xticks([0,2,4,6,8,10])
ax.legend(ncols=2,loc='lower center',bbox_to_anchor=(.5,1.002),borderaxespad=0,handletextpad=.2,columnspacing=2)
save(fig,'paired_gain')
fig,ax=plt.subplots(figsize=(3.5,2.47));base(ax)
for i,row in enumerate(p.itertuples()):ax.plot([row.E,row.C],[i,i],color='#a8b7c5',lw=.9)
for col,c,mark,lab in [('C',amber,'s','C'),('D',slate,'^','D'),('E',teal,'o','E')]:
 ax.scatter(p[col],np.arange(8),s=20,marker=mark,edgecolors='white',linewidths=.4,facecolors=c,label=lab,zorder=3)
ax.set(xlim=(0,.88),xlabel='RMSE of predicted power contrast')
ax.xaxis.set_major_locator(MultipleLocator(.2))
ax.legend(ncols=3,loc='lower center',bbox_to_anchor=(.5,1.),borderaxespad=0,handletextpad=.14,columnspacing=1.5)
save(fig,'power_prediction')
