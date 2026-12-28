"""Calibration of the C6 PRIMARY model from a subset of the 22 physical stations (26 sweep visits).
Everything (s coefficients, b0, b1, V_r, V_s, kappa_r, kappa_s, sigma_packet) uses the retained stations only."""
import json, os
from pathlib import Path
import numpy as np, pandas as pd
C6 = Path(os.environ.get('C6', '/home/user/w/research/awpl_c6_range_error_20261217'))
CFG = json.loads((C6/'coefficients.json').read_bytes()); H = CFG['geometry']['height_difference_m']
AY_MAP = CFG['geometry']['map_anchor_m'][1]; EDGES = CFG['covariance']['bin_edges_m'][1:-1]
rd = lambda n: pd.read_csv(C6/n, float_precision='round_trip')
POSES, RNG, POL, LEGA = rd('inputs/poses.csv'), rd('inputs/range_for_Vr.csv'), rd('inputs/polarization.csv'), rd('inputs/range_for_kappa.csv')
VIS, ST22 = rd('calibration/sweeps_26.csv'), rd('calibration/stations_22.csv')
KNOT = ST22.dx.to_numpy(); NADIR = int(np.argmin(np.abs(KNOT)))
VST = VIS.dx.diff().ge(CFG['geometry']['station_merge_gap_m']).cumsum().to_numpy()   # visit -> station 0..21
assert len(np.unique(VST)) == 22
def slant(dx, dy):
    d2 = np.square(dx)+np.square(dy); L = np.sqrt(d2+H*H); return L, d2/(L*L)
def basis(psi): a = 2*np.deg2rad(psi); return np.c_[np.ones(len(a)), np.cos(a), np.sin(a)]

class Data:
    """Per-visit data; stride/offset thins the headings of every sweep."""
    def __init__(self, stride=1, offset=0):
        self.v = []
        pol = {k: g for k, g in POL.groupby('pose_row')}; la = {k: g for k, g in LEGA.groupby('pose_row')}
        self.nh = []
        for i, name in enumerate(VIS.station):
            p = POSES[POSES.station == name].iloc[offset::stride]
            r = RNG[RNG.new_name == name]
            if stride > 1:
                dirs = np.sort(r.rf_dir.unique())[offset::stride]; r = r[r.rf_dir.isin(dirs)]
            tx = pd.concat([pol[k] for k in p.pose_row]).sort_values(['pose_row', 'txn'])
            a = pd.concat([la[k] for k in p.pose_row if k in la]).sort_values(['pose_row', 'txn'])
            ix = {k: j for j, k in enumerate(p.pose_row)}
            ta, aa = tx.pose_row.map(ix).to_numpy(), a.pose_row.map(ix).to_numpy()
            px, py, B = p.dx_m.to_numpy(), p.y_m.to_numpy()-AY_MAP, basis(p.psi_deg)
            c = np.linalg.lstsq(B, p.s_PRIMARY, rcond=None)[0]
            sd = tx.groupby('pose_row').s.std().to_numpy()
            s = tx.s.to_numpy()
            LA, FA = slant(px[aa], py[aa]); RL, RF = slant(r.dx.to_numpy(), r.dy.to_numpy())
            self.v.append(dict(p=np.deg2rad(p.psi_deg.to_numpy()), dx=np.median(px), dy=np.median(p.y_m)-AY_MAP, c=c, rmed=np.median(r.rng), px=px, B=B, sp=p.s_PRIMARY.to_numpy(),
                ta=ta, s=s, tm=ta[1:] == ta[:-1], ra=a.range_direct_m.to_numpy(), LA=LA, FA=FA, am=aa[1:] == aa[:-1],
                rng=r.rng.to_numpy(), RL=RL, RF=RF, sd=sd, st=VST[i], zone=int(np.digitize(abs(np.median(px)), EDGES))))
            self.nh.append(len(p))
def slope(dx, dy, r, b0):
    L, f = slant(dx, dy); den = np.sum(f*f); return float(np.sum(f*(r-L-b0))/den) if den > 0 else 0.0
def pooled_corr(res, masks):
    x = np.concatenate([r[1:][m] for r, m in zip(res, masks)]); y = np.concatenate([r[:-1][m] for r, m in zip(res, masks)])
    c = np.corrcoef(x, y)[0, 1]; return (1+c)/(1-c)

def calibrate(stations, data, fold='station', model='K3'):
    """stations: retained station indices (0..21). fold: 'station' or 'visit' (C6 archived rule)."""
    from models import Fit
    keep = sorted(stations); V = [v for v in data.v if v['st'] in keep]; one = len(keep) == 1
    f = lambda k: np.array([v[k] for v in V])
    dx, dy, C, rm, st, zone = f('dx'), f('dy'), f('c'), f('rmed'), f('st'), f('zone')
    M = lambda a: np.array([a[st == k].mean(0) for k in keep])
    mx, my, mC, mr = M(dx), M(dy), M(C), M(rm)
    i0 = int(np.argmin(np.abs(mx))); L0, F0 = slant(mx[i0], my[i0])
    b0 = float(mr[i0]-L0)                  # nadir retained: = r_med - H, as in C6. Otherwise nearest retained station.
    b1 = 0.0 if one else slope(mx, my, mr, b0)
    es, er, ep = [[], [], []], [[], [], []], []
    for i, v in enumerate(V):
        k = np.ones(len(V), bool)
        if not one: k = (st != st[i]) if fold == 'station' else (np.arange(len(V)) != i)
        pred = Fit([w for w, q in zip(V, k) if q], model, False).pred(v['px'], v['p']); z = 0 if one else zone[i]
        es[z].append(v['sp']-pred); ep.append(v['s']-pred[v['ta']])
        er[z].append(v['rng']-(v['RL']+b0+slope(dx[k], dy[k], rm[k], b0)*v['RF']))
    sig = float(np.median(np.concatenate([v['sd'] for v in V])))
    ms = lambda q: np.array([np.mean(np.square(np.concatenate(a))) if a else np.nan for a in q])
    vs, vr = ms(es)+sig**2, ms(er); empty = np.isnan(vs)
    vs[empty] = np.nanmax(vs); vr[empty] = np.nanmax(vr)
    kr = round(pooled_corr([v['ra']-(v['LA']+b0+b1*v['FA']) for v in V], [v['am'] for v in V]), 2)
    ks = round(pooled_corr(ep, [v['tm'] for v in V]), 2)
    F = Fit(V, model, True); prof, lo, hi = F.prof()
    return dict(b0=b0, b1=b1, vr=vr, vs=vs, kr=kr, ks=ks, sig=sig, empty=empty, prof=prof, lo=lo, hi=hi, mC=mC, n=len(keep), one=one, hm=F.hm, fit=F,
                grid=F.grid() if model in ('L2D', 'LF2D') else None)
def heldout(c, stations, data):
    """RMSE of pose-level s at the stations that were not retained (evaluation only)."""
    e = [v['sp']-c['fit'].pred(v['px'], v['p']) for v in data.v if v['st'] not in stations]
    return float(np.sqrt(np.mean(np.square(np.concatenate(e))))) if e else np.nan
if __name__ == '__main__':
    D = Data(); c = calibrate(range(22), D, 'visit'); cov = CFG['covariance']
    np.testing.assert_allclose(c['mC'], ST22[['c0', 'a', 'b']], atol=1e-11)
    np.testing.assert_allclose([c['b0'], c['b1'], c['kr'], c['ks'], c['sig'], *c['vr'], *c['vs']],
        [.8813, CFG['range_model']['b1_m_fitted'], 7.16, 8.76, cov['sigma_packet_s'], *cov['V_r_m2'], *cov['V_s']], atol=1e-10)
    print('C6 calibration reproduced from 22 stations (visit folds)')
    s = calibrate(range(22), D); print('station folds: sqrt V_s', np.sqrt(s['vs']), 'visit', np.sqrt(c['vs']), 'kappa', s['ks'], 'V_r', s['vr'], c['vr'])
