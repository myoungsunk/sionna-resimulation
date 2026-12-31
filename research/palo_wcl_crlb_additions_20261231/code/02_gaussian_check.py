"""Is the model error close to zero-mean Gaussian? Scale taken from other locations, never from the tested one."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common2 import *
from scipy import stats
R = centerline_lolo(); R['sd'] = np.nan
for j in R['loc'].unique():
    k = R['loc'] == j; o = R[~k & (R.z == R.z[k].iloc[0])]; R.loc[k, 'sd'] = rms(o.res)
sg = R.groupby('z').res.apply(rms); A = pd.read_csv(IN/'offcenter_predictions.csv', encoding='utf-8-sig'); A['sd'] = pd.Series(zone(A.u)).map(sg).values
rows = []
for nm, z, n in (('22-station centerline, location left out', R.res/R.sd, R['loc'].nunique()), ('35 stops off the centerline, scale from centerline', (A.s-A.E)/A.sd, A.station.nunique())):
    rows.append(dict(data=nm, locations=n, poses=len(z), mean=z.mean(), rms=rms(z), within_1sd=(abs(z) < 1).mean(), within_1p96sd=(abs(z) < 1.96).mean(), within_3sd=(abs(z) < 3).mean(), excess_kurtosis=stats.kurtosis(z), skew=stats.skew(z)))
T = pd.DataFrame(rows); print(T.round(3).T.to_string()); T.to_csv(OUT/'gaussian_check.csv', index=False); print('zone SD', sg.round(3).tolist())
