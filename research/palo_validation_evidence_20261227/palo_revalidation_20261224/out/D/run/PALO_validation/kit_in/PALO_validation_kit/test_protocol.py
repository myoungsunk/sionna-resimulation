"""Synthetic checks only. Does not use any experimental measurement."""
import numpy as np
import pandas as pd
from certify_area import evaluate

def check():
    # H_r g=0 and central difference of a joint rotation = H_s g.
    x,y,psi,a=1.8,-.4,.3,.2
    def s(x,y,p):return .65*np.cos(2*(p+a))+.1*x+.15*y
    def rotate(d):
        return x*np.cos(d)-y*np.sin(d),x*np.sin(d)+y*np.cos(d),psi+d
    eps=.00001
    assert abs((s(*rotate(eps))-s(*rotate(-eps)))/(2*eps)-(-.1*y+.15*x-1.3*np.sin(2*(psi+a))))<1e-8
    assert np.isclose(np.hypot(x,y),np.hypot(*rotate(.72)[:2]))
    d=pd.DataFrame([['A','0',1],['B','0',2],['B','45',2]],columns=['cell','heading','area_m2'])
    l=pd.DataFrame([['L1',1,1],['L2',4,2]],columns=['layout','n_installed','k_active'])
    r=l[['layout']].merge(d[['cell','heading']],how='cross').merge(pd.DataFrame({'block':np.arange(120)}),how='cross')
    r['expected_samples']=10
    v=r.drop(columns='expected_samples').assign(actual_samples=10,all_valid=1,max_position_m=.1,max_heading_deg=4.,max_age_s=.2)
    v=v.loc[~((v.layout=='L2')&(v.cell=='B')&(v.heading=='45'))]
    conf=dict(alpha=.05,p_required=.95,max_position_m=.3,max_heading_deg=5,max_age_s=.5)
    grid,cells,summary=evaluate(d,l,r,v,conf)
    assert np.allclose(summary.coverage_lower,[1,1/3]) and list(summary.all_cells_pass)==[True,False]
    assert np.isclose(grid.lower.max(),(.05/6)**(1/120))
    _,_,empty=evaluate(d,l,r,v.iloc[:0],conf)
    assert (empty.coverage_lower==0).all()
    # A never-visited cell must remain in the denominator.
    d.loc[len(d)]=['C','90',3]
    _,_,summary=evaluate(d,l,r,v,conf)
    assert np.allclose(summary.coverage_lower,[.5,1/6]) and (summary.unverified_cells==1).all()
    try:evaluate(d,l,r.iloc[1:],v,conf)
    except ValueError:pass
    else:raise AssertionError('missing key was not detected')
    print('Passed: joint rotation, exact bounds, missing samples, area weighting, unvisited cell, paired roster')
if __name__=='__main__':check()
