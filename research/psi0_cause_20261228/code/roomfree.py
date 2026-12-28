from models import *
if __name__ == '__main__':
    J = [(s_, k) for s_ in range(len(stn)) for k in range(-1, 12)]
    with get_context('fork').Pool(4) as p: o = p.map(roomfree, J, chunksize=1)
    R = []
    for nm, z, kk in (('ANCHOR/ROOM: free incident wave per station', 1, 42), ('ROOM free: + one extra wave per station', 2, 126)):
        f, c = np.zeros(n), np.zeros(n)
        for (s_, k), r in zip(J, o):
            if k < 0: f[r[0]] = r[z]
            else: m = r[0]; t = FG[m] == k; c[m[t]] = r[z][t]
        R.append(rep(nm, f, c, kk))
    d = pd.DataFrame(R); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/room_free.csv', index=False); pd.set_option('display.width', 220); print(d.round(3).to_string())
