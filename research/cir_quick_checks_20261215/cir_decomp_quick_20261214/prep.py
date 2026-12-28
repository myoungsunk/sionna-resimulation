"""Parse C2 tag_raw CIR (A1,B,A2) + truth position per txn -> cir_C2.pkl"""
import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
exec(open('/home/user/work/cir/rd.py').read())
run='C2'; U=inputs(run); Tr,delta=truth(run); X=txn(run)
p='/home/user/work/stage/inputs/C2/collection/capture/rf_stream/route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5'
tt=dict(zip(X.txn.astype(int),X.t))
R=[]
for txn_,o,ps in probes(p):
    if txn_ not in tt or any(q is None for q in ps): continue
    t=tt[txn_]
    if t<Tr.t.min() or t>Tr.t.max(): continue
    x=np.interp(t,Tr.t,Tr.x); y=np.interp(t,Tr.t,Tr.y)
    R.append(dict(txn=txn_,t=t,x=x,y=y,dx=x-AXd,dy=y-AYd,P=ps))
print(len(R),'txns; H',H,'AXd',AXd)
pickle.dump(dict(R=R,H=H),open('/home/user/work/cir/cir_C2.pkl','wb'))
