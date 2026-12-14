"""Fig. 4(a): LiDAR map (fixed structure as solid walls), 22 sweep stations, b_loop3 and C2 GT, anchor.
Frame: anchor-relative, dx = x - x_A along the corridor, dy = y - y_A (y_A is 1 cm off the corridor centre line). Same dx as the station table."""
import pickle,numpy as np,pandas as pd,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import ndimage as nd
OUT='/mnt/project-files/paper1_figs_20261214/fig04a/'
REAR0,LAT0=2.0476936631970295,0.00571432716697462; XA,YA=5.3586,0.0156; AXd,AYd=XA-REAR0,YA-LAT0
Mm=np.load('/home/user/work/stage/inputs/maps/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz')['xy_m']
M=Mm-np.array([XA,YA])                                  # anchor-relative
# fixed structure: 3 cm cells with >= 6 map points, closed twice, components >= 25 cells
res=0.03; X0,X1,Y0,Y1=-5.9,4.0,-1.6,1.6
H,xe,ye=np.histogram2d(M[:,0],M[:,1],bins=[np.arange(X0,X1+res,res),np.arange(Y0,Y1+res,res)])
occ=nd.binary_closing(H>=6,structure=np.ones((3,3)),iterations=2); lab,n=nd.label(occ); sz=nd.sum(occ,lab,range(1,n+1))
wall=np.isin(lab,1+np.where(sz>=25)[0]); xc=(xe[:-1]+xe[1:])/2; yc=(ye[:-1]+ye[1:])/2
ix=np.clip(np.digitize(M[:,0],xe)-1,0,len(xc)-1); iy=np.clip(np.digitize(M[:,1],ye)-1,0,len(yc)-1)
inb=(M[:,0]>=X0)&(M[:,0]<X1)&(M[:,1]>=Y0)&(M[:,1]<Y1); onwall=inb&wall[ix,iy]
# stations: 26 -> 22 (merge < 5 cm along the corridor)
S=pd.read_csv('/home/user/work/stage/eq5/station_sweep_points.csv').groupby('station')[['dx_m','x_m','y_m']].first().sort_values('x_m').reset_index()
grp=[];cur=[0]
for i in range(1,len(S)):
    if S.x_m[i]-S.x_m[cur[-1]]<0.05: cur.append(i)
    else: grp.append(cur); cur=[i]
grp.append(cur)
ST=pd.DataFrame([dict(id=k,members=';'.join(S.iloc[g].station),n_merged=len(g),dx_m=S.iloc[g].dx_m.mean(),dy_m=S.iloc[g].y_m.mean()-YA,
    x_map_m=S.iloc[g].x_m.mean(),y_map_m=S.iloc[g].y_m.mean()) for k,g in enumerate(grp,1)]); assert len(ST)==22
def gt(run):
    D=pickle.load(open(f'/home/user/work/r30w/zeta/rec_{run}.pkl','rb')); m=D['meta']; Tr=m['Tr']; k=(Tr.t>=m['t0'])&(Tr.t<=m['t1'])
    T=Tr.loc[k,['t','x','y']].copy(); T['t']-=T.t.iloc[0]
    return pd.DataFrame(dict(t_s=T.t,dx_m=T.x-AXd,dy_m=T.y-AYd,x_drive_m=T.x,y_drive_m=T.y,x_map_m=T.x+REAR0,y_map_m=T.y+LAT0))
B=gt('b_loop3_rf'); C=gt('C2')
# CSVs
ST.round(4).to_csv(OUT+'fig04a_stations22.csv',index=False)
B.round(4).to_csv(OUT+'fig04a_gt_b_loop3.csv',index=False); C.round(4).to_csv(OUT+'fig04a_gt_C2.csv',index=False)
pd.DataFrame(dict(dx_m=M[:,0],dy_m=M[:,1],x_map_m=Mm[:,0],y_map_m=Mm[:,1],fixed_wall=onwall.astype(int))).round(4).to_csv(OUT+'fig04a_map_points.csv',index=False)
pd.DataFrame([dict(dx_m=0.0,dy_m=0.0,x_map_m=XA,y_map_m=YA,height_m=1.8,note='ceiling anchor, horizontal position')]).to_csv(OUT+'fig04a_anchor.csv',index=False)
# wall centre lines: per 3 cm column (side walls) or row (rear wall), median of fixed-wall points, median-filtered over 7 cells
P=M[onwall]
def line(sel,along,across,lo,hi,step=0.03):
    Q=P[sel]; bins=np.arange(lo,hi+step,step); c=(bins[:-1]+bins[1:])/2; v=np.full(len(c),np.nan)
    k=np.digitize(Q[:,along],bins)-1
    for i in range(len(c)):
        m=k==i
        if m.sum()>=2: v[i]=np.median(Q[m,across])
    ok=np.isfinite(v); vf=v.copy(); vf[ok]=nd.median_filter(v[ok],size=7,mode='nearest')
    segs=[];cur=[]
    for i in range(len(c)):
        if not ok[i]:
            if len(cur)>1: segs.append(cur)
            cur=[]; continue
        if cur and abs(vf[i]-cur[-1][1])>0.04: cur.append((c[i]-step/2,cur[-1][1])); cur.append((c[i]-step/2,vf[i]))
        cur.append((c[i],vf[i]))
    if len(cur)>1: segs.append(cur)
    out=[]
    for sg in segs:
        a=np.array(sg); a=a if along==0 else a[:,::-1]
        if np.ptp(a[:,0])+np.ptp(a[:,1])>=0.15: out.append(a)
    return out
rear=P[:,0]<-5.0
WL=line((P[:,1]>0.5)&~rear,0,1,-5.3,X1)+line((P[:,1]<-0.5)&~rear,0,1,-5.3,X1)+line(rear,1,0,-1.1,1.1)
# join the rear wall to the side walls with short corner pieces
R_=[a for a in WL if np.ptp(a[:,1])>np.ptp(a[:,0])]; SW=[a for a in WL if np.ptp(a[:,0])>=np.ptp(a[:,1])]
for i,a in enumerate(SW):
    j=int(np.argmin(a[:,0])); p=a[j]
    for r in R_:
        ends=r[[0,-1]]; d=np.hypot(*(ends-p).T); e=ends[int(np.argmin(d))]
        if d.min()<0.35: WL.append(np.array([e,[e[0],p[1]],p]))
# figure
plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','Liberation Serif'],'mathtext.fontset':'custom',
    'mathtext.rm':'Liberation Serif','mathtext.it':'Liberation Serif:italic','mathtext.bf':'Liberation Serif:bold',
    'pdf.fonttype':42,'ps.fonttype':42,'font.size':8,'axes.labelsize':8,'legend.fontsize':7,'xtick.labelsize':7,'ytick.labelsize':7,'axes.linewidth':0.6})
fig,ax=plt.subplots(figsize=(3.5,1.75))
for a in WL: ax.plot(a[:,0],a[:,1],'-',c='k',lw=1.1,solid_capstyle='butt',zorder=1)
ax.plot([],[],'-',c='k',lw=1.1,label='Walls (LiDAR map)')
ax.plot(B.dx_m,B.dy_m,'-',c='#1f4e9c',lw=0.7,label='Loop GT',zorder=2)
ax.plot(C.dx_m,C.dy_m,'-',c='#c0392b',lw=0.7,label='Zigzag GT',zorder=3)
ax.plot(ST.dx_m,ST.dy_m,'o',ms=2.6,mfc='white',mec='k',mew=0.6,ls='none',label='Sweep stations (22)',zorder=4)
ax.plot(0,0,'^',ms=5.5,mfc='#f1c40f',mec='k',mew=0.6,ls='none',label='Anchor',zorder=5)
ax.set_aspect('equal'); ax.set_xlim(-5.65,3.7); ax.set_ylim(-1.25,1.25)
ax.set_xlabel('$dx$ (m)'); ax.set_ylabel('$dy$ (m)'); ax.tick_params(direction='in',length=2.5,width=0.5)
ax.legend(loc='lower center',bbox_to_anchor=(0.5,1.01),ncol=3,frameon=False,handlelength=1.4,columnspacing=0.9,borderaxespad=0.1)
fig.tight_layout(pad=0.2)
fig.savefig(OUT+'fig04a.png',dpi=600,bbox_inches='tight',pad_inches=0.02); fig.savefig(OUT+'fig04a.pdf',bbox_inches='tight',pad_inches=0.02)
# wall outlines as polylines for Origin
rows=[]
for pid,seg in enumerate(WL):
    for v in seg: rows.append(dict(poly_id=pid,dx_m=v[0],dy_m=v[1]))
pd.DataFrame(rows).round(4).to_csv(OUT+'fig04a_wall_lines.csv',index=False)
print('walls points',onwall.sum(),'of',inb.sum(),'polys',len(WL))
