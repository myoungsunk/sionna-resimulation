from pathlib import Path
import pandas as pd,numpy as np,matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.ticker import MultipleLocator
mpl.rcParams.update({'font.size':9.2,'axes.titleweight':'bold','axes.titlelocation':'left','axes.titlepad':9,'axes.titlesize':10,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#17354a','text.color':'#17354a','axes.edgecolor':'#8194A1','axes.linewidth':.65,'xtick.color':'#425b6b','ytick.color':'#425b6b','xtick.major.size':3,'ytick.major.size':3,'legend.frameon':False,'pdf.fonttype':42,'savefig.pad_inches':.025})
base=Path(__file__).resolve().parent
s=pd.read_csv(base/'stations.csv')
t=pd.read_csv(base/'input/stations_22.csv')
p=pd.read_csv(base/'pairs.csv').query("mode=='main'")
teal='#00796C';navy='#1b465e';rust='#B94B19';blue='#2462A4'
def fmt(ax):
 ax.grid(axis='y',color='#d9e2e7',lw=.65,zorder=-1)
 ax.set_axisbelow(True)
def save(fig,name):
 fig.savefig(base/(name+'.pdf'))
 fig.savefig(base/(name+'.png'),dpi=275)
 plt.close(fig)
fig,ax=plt.subplots(figsize=(8,2.45))
fig.subplots_adjust(left=.083,right=.985,top=.81,bottom=.225)
fmt(ax)
ax.set(xlim=(-3.65,3.95),ylim=(-.52,.68),yticks=[-.3,0,.3,.6],xlabel='Longitudinal offset from anchor, u (m)',ylabel='Lane y (m)')
for y in [.3,-.3]:ax.axhline(y,color='#a1b3bd',lw=.8,ls='--',zorder=1)
for i in range(1,12):
 z=s[s.no==i];ax.plot(z.u,z.flat_y,color='#d1dce2',lw=.9,zorder=1)
ax.scatter(t.dx,t.dy+.0156,s=14,c=navy,marker='s',label='R5 calibration',zorder=2)
for n,c,j in [('A1',teal,'o'),('A2',rust,'^')]:
 z=s[s.lane==n]
 ax.scatter(z.u,z.flat_y,s=30,c=c,marker=j,label=f'{n}  ({len(z)})',zorder=3)
ax.scatter([0],[.0156],marker='*',s=113,edgecolor='white',lw=.65,c=blue,label='Anchor',zorder=4)
for idx in [1,8,9,12,13,20,24]:
 z=s[(s.no==idx)&(s.lane=='A1')].iloc[0]
 ax.text(z.u,z.flat_y+(.13 if idx!=8 else .23),str(idx).zfill(2),ha='center',va='center',color=teal,fontsize=8)
ax.text(.30,-.33,'No matching A2 stops beyond P011',color='#6a7d89',fontsize=8.8,va='center')
ax.legend(ncol=4,loc='lower center',bbox_to_anchor=(.5,1.01),fontsize=8.6)
save(fig,'station_map')
fig,(ax,az)=plt.subplots(1,2,figsize=(8,3.05),gridspec_kw={'width_ratios':[1.2,1]})
fig.subplots_adjust(left=.077,right=.98,bottom=.19,top=.86,wspace=.31)
fmt(ax);fmt(az)
ax.set_title('(a)   Effective axis along the corridor')
ax.plot(t.dx,.5*np.rad2deg(np.unwrap(np.arctan2(t.b,t.a))),lw=1.45,color=navy,label='R5')
for n,c,j in [('A1',teal,'o'),('A2',rust,'^')]:
 z=s[s.lane==n]
 ax.scatter(z.u,z.chi,s=26,c=c,marker=j,label=n,edgecolor='white',lw=.5,zorder=4)
ax.set(xlim=(-3.7,3.9),ylim=(-40,22),xlabel='Longitudinal offset, u (m)',ylabel='Fitted axis, χ (deg)')
ax.set_xticks([-3,-2,-1,0,1,2,3])
ax.legend(loc='lower right',ncol=3,columnspacing=.8,handlelength=1.4,handletextpad=.25,fontsize=8.2)
az.set_title('(b)   Matched pairs across lanes')
az.plot(p.no,p.d_phi,lw=1.5,ls='--',color=rust,marker='x',ms=4.5,label='R: bearing change')
az.axhline(0,lw=1.25,color=navy,label='W: zero change')
az.scatter(p.no,p.d_chi,s=26,edgecolor='white',lw=.5,c=teal,zorder=4,label='Measured axis change')
az.set(xlim=(.4,11.6),ylim=(-98,15),xlabel='Station pair (A1 minus A2)',ylabel='Angular change (deg)')
az.set_xticks(p.no)
az.legend(loc='lower left',ncol=1,handlelength=1.6,fontsize=8.05)
save(fig,'pair_axes')
fig,(ax,az)=plt.subplots(1,2,figsize=(8,2.45))
fig.subplots_adjust(left=.08,right=.97,top=.81,bottom=.21,wspace=.24)
f=pd.read_csv(base/'frozen_predictions.csv')
for side,(j,ax) in enumerate([(5,ax),(10,az)]):
 fmt(ax)
 for lane,color,sym in [('A1',teal,'o'),('A2',rust,'^')]:
  z=f[(f.no==j)&(f.lane==lane)];row=s[(s.no==j)&(s.lane==lane)].iloc[0]
  ax.scatter(z.psi%360,z.s,marker=sym,c=color,s=14,edgecolor='white',lw=.35,zorder=4,label=lane)
  phi=np.arange(361)
  ax.plot(phi,row.offset+row.amp*np.cos(2*np.deg2rad(phi-row.chi)),color=color,lw=1.15)
 ax.set(xlim=(-3,363),ylim=(-1.15,1.15),xticks=[0,90,180,270,360],xlabel='Heading (deg)')
 if not side:ax.set_ylabel('Power contrast')
 ax.set_title(f'P{j:03d}    |    Δχ = {p[p.no==j].d_chi.iloc[0]:+.1f}°')
 ax.legend(ncol=2,loc='upper center',bbox_to_anchor=(.77,1.28),fontsize=8,handlelength=1.1,handletextpad=.2,columnspacing=.6)
save(fig,'two_sweeps')
