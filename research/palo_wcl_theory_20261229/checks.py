from shared import *
def read(n):return pd.read_csv(tab/(n+'.csv'))
ref=pd.read_csv(root/'results/primary_seeds.csv')
for name in c.O:
 U,X,T=check_input(name)
 rerun=sc.RUN(U,X,T,[conf('A')])
 q,num=sc.grid_score(U,T,rerun['hist'],U[0,0],U[-1,0])
 a=ref[(ref.arm=='A')&(ref.drive==name)].sort_values('seed')
 np.testing.assert_allclose(q['head'][0],a.heading_deg,rtol=0,atol=1e-8)
 np.testing.assert_allclose(q['xy'][0],a.xy_cm,rtol=0,atol=1e-8)
x=ref.groupby(['drive','arm'])[['heading_deg','xy_cm']].median().reset_index()
write(x,'s6_continuous')
assert len(x)==40
assert len(read('s2_matched'))==894 and read('s2_ports').n.sum()==26090
assert len(read('s6_reset_seeds'))==181*20
assert len(read('s6_combined'))==181*3
m=read('macro_average').query("mode=='joint' and seconds>=5").melt(['mode','deg','seconds'],var_name='model')
d=read('s4_summary').query("weight=='equal'").merge(m)
assert len(d)==60
np.testing.assert_allclose(d.hit,d.value,rtol=0,atol=1e-10)
assert (read('s7_select').groupby(['policy','seed']).accepted.sum()==9034).all()
f=read('s1_full')
for col in ('rank4','rank6','rank8'):
 assert (f[col]==np.where(f.model=='B',4,5)).all()
t=read('s6_combined').query("model=='E'")
assert (t.reset_gain>0).sum()==122
assert len(read('s7_synth'))==8*8*6
fa=read('s6_factors')
assert len(fa)==8*8*20
ss=read('s6_factor_summary').set_index('model')
for m,k in [('m000','shared_error'),('m111','error')]:
 held=read('s2_heldout').query('1<=id<=20')
 assert abs(ss.at[m,'heldout_rmse']-(held[k]**2).mean()**.5)<1e-9
print('All cross-checks passed.')
