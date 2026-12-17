from plot import *
f=fig(6.6,'방위 포함률은 구간 폭에 얼마나 좌우됐을까?','파란 막대는 C6의 구간 폭을 유지한 경우, 초록 막대는 StrongGuide의 구간 폭을 적용한 경우입니다. 오른쪽 표는 각 조건의 실제 포함률입니다.',False)
a=csv('yaw_crosscheck').set_index('run').loc[runs]
a.loc['avg']=a.mean()
ax=f.add_axes([.17,.135,.54,.628])
axis(ax);ax.set_xlim(-5,14.5);ax.set_ylim(8.5,-.65);ax.set_xticks([-5,0,5,10,14]);ax.set_yticks([])
ax.grid(axis='x',color=line);ax.axvline(0,color=ink,lw=.85)
ax.axhline(7.5,color='#8696a4',lw=1);ax.axhline(1.5,color=line,lw=1)
ax.text(-5,-1.13,'C6 대비 방위 95% 포함률의 변화 (%p)',weight='bold',fontsize=12.5)
for x,l,c in [(15.15,'C6 기본',ink),(18.4,'폭 고정',blue),(21.72,'SG 자체',green)]:
 ax.text(x,-1.13,l,ha='center',weight='bold',c=c,fontsize=12)
for i,(_,row) in enumerate(a.iterrows()):
 u=row['SG_error_C6_width_pct']-row.C6_pct;v=row.delta_pp
 ax.text(-5.36,i,(names+['8개 주행 평균'])[i],ha='right',va='center',weight='bold' if i==8 else 'normal',fontsize=11.7)
 ax.barh(i-.165,u,height=.255,color=blue)
 ax.barh(i+.165,v,height=.255,color=green)
 for x,z,c in [(15.15,row.C6_pct,ink),(18.4,row.SG_error_C6_width_pct,blue),(21.72,row.SG_pct,green)]:
  ax.text(x,i,f'{z:.2f}%',ha='center',va='center',fontsize=11.4,c=c,weight='bold' if i==8 else 'normal')
 for shift,z,c in [(-.165,u,blue),(.165,v,green)]:
  ax.text(z+.12*np.sign(z),i+shift,f'{z:+.2f}',c=c,fontsize=9.4,va='center',ha='left' if z>0 else 'right',weight='bold')
f.legend([Rectangle((0,0),1,1,color=blue),Rectangle((0,0),1,1,color=green)],['SG 오차 + C6 폭','SG 오차 + SG 폭'],frameon=False,ncol=2,loc='center right',bbox_to_anchor=(.965,.932),fontsize=11)
f.text(.04,.029,'같은 시점과 초기값을 짝지어 저장된 방위 오차와 구간 폭만 교차 비교했습니다. EKF 내부에서 사용하는 측정 분산은 바꾸지 않았습니다.',fontsize=10.6,c=grey)
done(f,'05_width')

