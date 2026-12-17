navy='#102B43';sub='#445D72';muted='#596F81';rule='#D7E2E8';pale='#F2F6F8';green='#008477';red='#CB5324'
gaincol='#00675D';losscol='#9F3916';white='#FFFFFF'
W=1060
def tx(x,y,s,sz=14,c=navy,b=False,ha='left',font=None):
 kw={} if not font else dict(family=font)
 return ax.text(x,y,s,fontsize=sz,color=c,weight='bold' if b else 'normal',ha=ha,va='center',**kw)
def ct(x,y,*args,**kwargs):return tx(x,y,*args,ha='center',**kwargs)
def line(x,y,x1,y1,color=rule,lw=.8):
 ax.plot([x,x1],[y,y1],color=color,lw=lw,solid_capstyle='butt')
def rect(x,y,w,h,c):
 ax.add_patch(Rectangle((x,y),w,h,lw=0,fc=c))
def start(h,k,label,title,subtitle):
 global fig,ax
 fig=plt.figure(figsize=(W/72,h/72),facecolor=white,dpi=114)
 ax=fig.add_axes([0,0,1,1],xlim=(0,W),ylim=(h,0));ax.axis('off')
 rect(28,21,4,14,green);tx(41,27,f'CIR   /   V7      {k:02d}     {label}',12,sub,True)
 tx(28,62,title,22,navy,True);tx(28,96,subtitle,13,sub)
 if k!=3:
  rect(829,19,10,10,green);tx(846,24,'+  오차 감소',11.8,gaincol,True)
  rect(939,19,10,10,red);tx(956,24,'-  오차 증가',11.8,losscol,True)
 line(28,119,W-28,119,navy,1.1)
def finish(name):
 fig.savefig(place/(name+'.png'),dpi=preview,facecolor='white')
 plt.close(fig)
def sgn(v):return gaincol if v>=0 else losscol
def signed(v):return f'{v:+.2f}%'.replace('-','−')
def tile(cx,y,width,ht,v,vlim,sz=14,b=False):
 t=min(1,(abs(v)/vlim)**.73)
 bg=np.array(to_rgb('#F4F7F9'))*(1-t)+np.array(to_rgb('#00645C' if v>=0 else '#AA3813'))*t
 rect(cx-width/2,y-ht/2,width,ht,bg)
 ct(cx,y,signed(v),sz,white if t>.60 else (navy if t>.21 else sgn(v)),b or t>.5,font='DejaVu Sans')

