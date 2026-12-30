"""Generate the two-column print panel from verify.py results."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.ticker import FixedLocator
root=Path(__file__).resolve().parent
r5=pd.read_csv(root/'input/stations_22.csv')
s=pd.read_csv(root/'results/stations.csv')
p=pd.read_csv(root/'results/pair_errors.csv')
assert len(s)==35 and len(p)==11 and (abs(p.err_W)<abs(p.err_R)).all()
blue='#214e81';teal='#00776b';rust='#b24612';gray='#526274';ink='#12283c';grid='#d4dde3'
mpl.rcParams.update({'font.family':'STIXGeneral','mathtext.fontset':'stix','font.size':8,
 'axes.labelsize':8.1,'axes.labelpad':1.4,'axes.spines.right':False,'axes.spines.top':False,
 'legend.frameon':False,'legend.fontsize':7.2,'xtick.labelsize':7.1,'ytick.labelsize':7.2,
 'axes.edgecolor':gray,'axes.linewidth':.5,'axes.labelcolor':ink,'text.color':ink,
 'xtick.color':ink,'ytick.color':ink,'xtick.major.width':.45,'ytick.major.width':.45,
 'xtick.major.size':2,'ytick.major.size':2,'xtick.major.pad':2,'ytick.major.pad':2,
 'pdf.fonttype':42,'ps.fonttype':42,'lines.linewidth':1.1})
fig=plt.figure(figsize=(7.16,1.92))
a,b,c=axes=[fig.add_axes(u) for u in [[.059,.213,.248,.605],[.389,.213,.244,.605],[.716,.213,.271,.605]]]
for ax,letter in zip(axes,'abc'):
    ax.grid(axis='y',lw=.38,color=grid)
    ax.set_axisbelow(True)
    ax.text(-.038,1.105,'('+letter+')',weight='bold',transform=ax.transAxes,fontsize=8.2)
def legend(ax,n,x=.58):
    ax.legend(ncol=n,loc='lower center',bbox_to_anchor=(x,1.053),borderaxespad=0,handlelength=1.12,columnspacing=.85,handletextpad=.3,borderpad=.15)
for _,g in s[s.no<=11].groupby('no'):
    a.plot(g.u,g.v,color='#b5c6d1',lw=.55,zorder=1)
a.axhline(0,color=gray,lw=.45,ls='--')
a.scatter(r5.dx,r5.dy,marker='s',s=7,c=blue,label='R5',zorder=2)
a.scatter(0,0,c=ink,marker='*',s=45,edgecolor='white',lw=.42,zorder=4)
a.annotate('Anchor',xy=(.04,-.012),xytext=(.72,-.27),arrowprops=dict(arrowstyle='->',lw=.55,color=gray),fontsize=7.1)
a.set(xlim=(-3.7,4),ylim=(-.46,.45),xticks=range(-3,4),yticks=[-.3,0,.3],xlabel=r'Longitudinal offset $u$ (m)',ylabel=r'Lateral offset $v$ (m)')
for name,color,mk in [('A1',teal,'o'),('A2',rust,'^')]:
    d=s[s.lane==name]
    for ax,y in [(a,d.v),(c,d.chi)]:
        ax.scatter(d.u,y,marker=mk,color=color,s=9 if mk=='o' else 12,edgecolor='white',lw=.31,label=name,zorder=4)
legend(a,3,.60)
b.plot(p.pair,p.phi,'x--',color=rust,lw=.82,ms=3.9,label=r'$\Delta\phi$')
b.axhline(0,color=gray,lw=.57)
b.scatter(p.pair,p.chi,c=teal,s=12,edgecolor='white',lw=.32,zorder=4,label=r'$\Delta\chi$')
b.set(xticks=p.pair,yticks=[-90,-60,-30,0],xlim=(.45,11.55),ylim=(-99,16),xlabel='Matched stop pair',ylabel='Change (deg)')
b.text(.042,.406,r'RMS of $\Delta\chi$' + '   %.2f°'%np.sqrt(np.mean(p.err_W**2)),transform=b.transAxes,fontsize=7.1)
b.text(.042,.157,r'RMS of $\Delta\chi-\Delta\phi$' + '   %.2f°'%np.sqrt(np.mean(p.err_R**2)),transform=b.transAxes,fontsize=7.1)
legend(b,2,.59)
t=np.unwrap(np.arctan2(r5.b,r5.a))*90/np.pi
cm=np.arctan2(r5.b.mean(),r5.a.mean())*90/np.pi
c.plot(r5.dx,t,color=blue,marker='s',ms=2.55,lw=.94,label='R5',zorder=2)
c.axhline(cm,color=gray,lw=.65,ls=(0,(3,2)))
c.plot([r5.dx.max(),s.u.max()],[t[-1]]*2,color=blue,lw=.8,ls=':')
c.annotate(r'$\bar{\chi}$',xy=(-3.5,cm),xytext=(-3.6,4.5),color=gray,fontsize=8.3)
c.set(xlim=(-3.8,4),ylim=(-39,22),xticks=range(-3,4),yticks=[-30,-15,0,15],xlabel=r'Longitudinal offset $u$ (m)',ylabel=r'Effective axis $\chi$ (deg)')
legend(c,3,.59)
fig.savefig(root/'Fig2-Axis.pdf',metadata={'CreationDate':None,'ModDate':None})
fig.savefig(root/'Fig2-Axis.png',dpi=480)
