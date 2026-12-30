"""Exploratory comparison only. Correct E toward the station fits on each nominal rail."""
import numpy as np
from analysis import interp,x,cf
def build(train):
 profiles=[]
 for lane in ('A1','A2'):
  q=train[train.lane==lane].sort_values('u')
  phase=np.deg2rad(2*q.chi)
  obs=np.column_stack([q.offset,q.amp*np.cos(phase),q.amp*np.sin(phase)])
  # Include a .30 m transition back to E beyond each longitudinal endpoint.
  xs=np.r_[q.u.min()-.30,q.u,q.u.max()+.30]
  delta=np.vstack([np.zeros(3),obs-interp(q.u),np.zeros(3)])
  profiles.append((xs,delta))
 return profiles
def corr(u,v,profiles):
 y=np.zeros((len(u),3));gx=np.zeros_like(y);gy=np.zeros_like(y)
 for sign,(xs,delta) in zip([1.,-1.],profiles):
  i=np.searchsorted(xs,u,side='right').clip(1,len(xs)-1)-1
  g=(delta[i+1]-delta[i])/(xs[i+1]-xs[i])[:,None]
  a=delta[i]+(u-xs[i])[:,None]*g
  w=np.clip(v*sign/.30,0,1)*((u>=xs[0])&(u<xs[-1]))
  y+=a*w[:,None];gx+=g*w[:,None]
  gy+=(sign/.30)*a*((w>0)&(w<1))[:,None]
 return y.T,gx.T,gy.T
