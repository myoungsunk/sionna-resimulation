from gate import *
rows={int(r['pose_id']):r for r in csv.DictReader(open('reference_poses.csv'))}
vals=[[] for _ in range(21)]
seen=[];err=[]
for i in range(25):
    z=np.load('fit_%03d.npz'%i)
    seen.extend(z['idx']);err.append(z['err'])
    a={round(float(rows[k]['dx'])/.3)+10 for k in z['idx']}
    assert len(a)==1
    h,l,y=z['h'],z['l'],z['yaw']
    vals[a.pop()].append([harmonic(y,p) for p in [(abs(l)**2).mean(1),abs(first(h)[1])**2,(abs(h)**2).mean(1),z['proj']]])
assert sorted(seen)==sorted(rows) and len(seen)==864
v=np.array([abs(np.mean(t,axis=0)) for t in vals])
audit('P1_R5_check',v[:,:3])
ref=np.loadtxt('fig.csv',delimiter=',',skiprows=1)
mae=abs(v[:,1:3]-v[:,:1]).mean(0)
print('projection',abs(v[:,3]-v[:,0]).mean(), 'archive H diff',np.max(err,axis=0))
assert abs(v[:,:3]-ref[:,2:]).max()<1e-12 and np.allclose(mae,[.013,.096],rtol=0,atol=.0005)
print('PASS')
