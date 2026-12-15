import json,numpy as np
def details(rs,policies,out,merge):
    a=rs.AXd
    st=rs.ST.sort_values('dx').reset_index(drop=True)
    st22=merge(st)
    d=np.diff(st22.dx)
    short=np.nonzero(np.diff(st.dx)<.05)[0]
    assert len(short)==4 and len(st22)==22 and len(policies)==36
    rec=dict(merge_gaps_m=[dict(pair=st.station[i:i+2].tolist(),gap_m=float(st.dx[i+1]-st.dx[i])) for i in short],min_gap_22_m=float(d.min()),max_gap_22_m=float(d.max()),frozen_base_range_variances=rs.RR['elev'].tolist(),fixed_psi_minus125_PRIMARY_M5={})
    x=a+np.linspace(-3.3,3.04,1269)
    psi=np.full_like(x,np.deg2rad(-125.))
    active=(x-a>=1.95)&(x-a<=2.20)
    for grid in ['st26','st22_lin','st22_pchip']:
        geom=policies['PRIMARY','M5',grid]['geom']
        _,hx,_=geom.hs(x,psi)
        rec['fixed_psi_minus125_PRIMARY_M5'][grid]=dict(max_abs_Hx_corridor=float(abs(hx).max()),max_abs_Hx_near_P019=float(abs(hx[active]).max()))
    g26,g22=[policies['PRIMARY','M5',g]['geom'] for g in ['st26','st22_lin']]
    dc=g22.c-g26.c
    rec.update(elev_coefficients_st26=g26.c.tolist(),elev_coefficients_st22=g22.c.tolist(),max_abs_range_prediction_difference_bound_m=float(max(abs(dc[0]),abs(dc.sum()))))
    x=a+.35*st22.dx.values[:-1]+.65*st22.dx.values[1:]
    p=np.linspace(-np.pi,np.pi,len(x))
    step=1e-6
    worst=0.
    for (m,model,k),item in policies.items():
        if k!='st22_pchip':continue
        g=item['geom']
        h,hx,hp=g.hs(x,p)
        estx=(g.hs(x+step,p)[0]-g.hs(x-step,p)[0])/(2*step)
        estp=(g.hs(x,p+step)[0]-g.hs(x,p-step)[0])/(2*step)
        worst=max(worst,abs(estx-hx).max(),abs(estp-hp).max())
        linear=policies[m,model,'st22_lin']['geom']
        np.testing.assert_array_equal(g.hr(x,p),linear.hr(x,p))
        xx=a+st22.dx.values
        np.testing.assert_allclose(g.hs(xx,p[0])[0],linear.hs(xx,p[0])[0],atol=1e-12,rtol=0)
        assert np.array_equal(g.hs(a+np.array([-4.,4.]),np.zeros(2))[1],np.zeros(2))
    assert worst<1e-7
    rec['max_abs_pchip_derivative_error_interior']=float(worst)
    print(json.dumps(rec,indent=2))
    (out/'policy_checks.json').write_text(json.dumps(rec,indent=2))

