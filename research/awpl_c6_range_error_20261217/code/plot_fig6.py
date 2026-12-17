from pathlib import Path
import numpy as np, pandas as pd, json,hashlib,os
import sys
if len(sys.argv) != 2:
    raise SystemExit('Usage: python code/plot_fig6.py NEW_OUTPUT_DIRECTORY')
ROOT = Path(__file__).resolve().parents[1]
D = Path(sys.argv[1])
D.mkdir(parents=True, exist_ok=False)
os.environ['MPLCONFIGDIR']=str(D/'mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
plt.rcParams.update({'font.family':'Times New Roman','font.size':7.9,'svg.fonttype':'none','pdf.fonttype':42,'axes.linewidth':.55,'path.simplify':False,'axes.unicode_minus':True})
for mode in ['horizontal']:
    fig,axs=plt.subplots(2,1,figsize=(2.84,2.65))
    for ax,route in zip(axs,['Loop','Zigzag']):
        v=pd.read_csv(ROOT/'figures'/f'Fig6_{route}.csv')
        loop=route=='Loop'
        for key,c,lw,style in [('DR','#656565',.8,'-'),('DR + range','#1541cd',.76,'--'),('Proposed','#d51018',.88,'-')]:
            ax.plot(v.time_s,v[key],label=key,ls=style,c=c,lw=lw)
        ax.set_xlim(0,1460 if loop else 370)
        ax.set_ylim((-111,22) if loop else (-6,16))
        assert v.iloc[:,2:].min().min()>=ax.get_ylim()[0] and v.iloc[:,2:].max().max()<=ax.get_ylim()[1]
        ax.set_xticks(np.arange(0,1451,200) if loop else np.arange(0,369,50))
        ax.set_yticks(np.arange(-100,21,20) if loop else np.arange(-5,16,5))
        ax.axhline(0,c='#999999',lw=.35,zorder=0)
        ax.set_ylabel('Heading error (deg)',fontsize=8.3,labelpad=2)
        ax.tick_params(direction='in',length=2.7,width=.50,pad=2.5,top=True,right=True)
        ax.text(.035,.15,route,ha='left',va='center',transform=ax.transAxes,weight='bold',fontsize=8.3)
    axs[1].set_xlabel('Time (s)',fontsize=8.5,labelpad=1.5)
    fig.legend(*axs[0].get_legend_handles_labels(),frameon=False,ncol=3,loc='upper center',bbox_to_anchor=(.54,1.01),columnspacing=.94,handletextpad=.32,handlelength=1.8,fontsize=8)
    fig.subplots_adjust(left=.178,right=.978,top=.893,bottom=.135,hspace=.335)
    for ext in ('pdf','svg','png'):fig.savefig(D/f'Fig6_{mode}.{ext}',dpi=1268)
    fig.savefig(D/f'preview_{mode}.png',dpi=220)
    plt.close(fig)
