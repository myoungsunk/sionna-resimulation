from pathlib import Path
import numpy as np, sys, csv, hashlib
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
out=Path(__file__).resolve().parent
src=out/'P1'
sys.path.insert(0,str(out))
from gate import fit
x=np.arange(-10,11)*.30
colors={'A':'#135696','B':'#d05024','B_co':'#00846d','C':'#8644b0'}
results={}
for c in colors:
    with np.load(src/(c+'_P1.npz')) as z:
        np.testing.assert_allclose(z['dx_m'],x.repeat(36),atol=1e-14,rtol=0)
        np.testing.assert_array_equal(z['psi_deg'],np.tile(np.arange(0,360,10),21))
        h,l,y=z['H_full'],z['H_los'],z['psi_deg']
        vals=results[c]=np.array([fit(h[i:i+36],l[i:i+36],y[i:i+36]) for i in range(0,756,36)])
        if c=='A':
            np.testing.assert_allclose(vals,np.loadtxt(out.parent/'grid_replay.csv',delimiter=',',skiprows=1)[:,5:8],rtol=0,atol=1e-12)
        print(c, 'mean', vals.mean(0),'directly below anchor',vals[10])
np.savetxt(out/'Fig3_ideal.csv',np.column_stack([x,*results.values()]),delimiter=',',header='dx_m,'+','.join(c+'_'+p for c in colors for p in ['LoS','FP','Total']),comments='',fmt='%.15g')
mpl.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'font.size':12,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(12,6.9))
fig.subplots_adjust(left=.085,right=.975,top=.79,bottom=.14)
fig.text(.085,.922,'Heading contrast across the corridor sweep',fontsize=21,weight='bold',color='#142d42')
fig.text(.086,.865,'F6   /   Ideal grid, Fig. 3 method      •      21 offsets, 21 yaw sweeps, 756 poses per configuration',color='#42586b')
styles=[((0,(5,3)),None,1.5),('-', 'o',2.2),((0,(1,2)), 'x',1.3)]
zoom=ax.inset_axes([.074,.205,.88,.347],zorder=7)
zoom.set(xlim=(-3.08,3.08),ylim=(0,.10),xticks=np.arange(-3,3.1,.6),yticks=[0,.025,.05,.075,.10])
zoom.tick_params(labelsize=9,length=0,pad=5,colors='#41516a')
zoom.grid(color='#dce5eb',linewidth=.65)
zoom.set_facecolor('#f7fafc')
zoom.set_title('B, B_co and C   /   same curves, expanded scale',loc='left',fontsize=10.5,color='#334a5e',pad=7)
for sp in zoom.spines.values():sp.set_color('#b1bdc6')
for c,col in colors.items():
    for k,(ls,m,w) in enumerate(styles):
        for panel in ([ax] if c=='A' else [ax,zoom]):
            panel.plot(x,results[c][:,k],color=col,ls=ls,lw=w,marker=m,ms=4.8,mfc='white',mew=1.25,zorder=[3,5,2][k],dash_capstyle='round')
ax.set(xlim=(-3.08,3.08),ylim=(0,1.05),xticks=np.arange(-3,3.1,.6),yticks=np.arange(0,1.01,.2))
ax.set_xlabel(r'Longitudinal offset $\Delta x$ (m)',labelpad=10)
ax.set_ylabel(r'Second-harmonic amplitude $\eta$',labelpad=10)
ax.grid(color='#dbe3ea',linewidth=.7)
ax.set_axisbelow(True)
ax.tick_params(length=0,pad=7,colors='#324659')
for sp in ax.spines.values():sp.set_color('#b1bdc6')
ax.legend(handles=[Line2D([],[],lw=3,color=col,label=lab) for col,lab in zip(colors.values(),['A  Dual LP','B  LP pair','B_co  LP pair (−90°)','C  RHCP pair'])]+[Line2D([],[],color='#344253',linestyle=ls,marker=m,lw=w,label=lab,mfc='white',dash_capstyle='round') for (ls,m,w),lab in zip(styles,['LoS','First path','Total power'])],loc='lower left',bbox_to_anchor=(-.012,1.005),frameon=False,ncol=7,fontsize=10.5,columnspacing=1.25,handlelength=2,handletextpad=.5)
for ext in ['png','pdf']:fig.savefig(out/('Fig3_ideal.'+ext),dpi=220)


