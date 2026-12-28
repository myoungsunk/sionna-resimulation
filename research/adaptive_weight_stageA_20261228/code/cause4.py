"""Check of the reason: weights from the TRUE e^2 against weights from the PRESENT nu^2, on the states of F. nu = e + g; g is what pulls the heading back.
For each rule: share of the total variance reduction kept, share of the needed pull (K g) kept, and the net push of the s error along the present heading error after weighting (deg per drive; negative = helps, positive = drives it away)."""
from cause import *
if __name__ == '__main__':
    SH = pickle.load(open(W/'shadow.pkl', 'rb')); r = {n: (SH[n]['e']**2/np.interp(SH[n]['r'], VK, VS)).mean() for n in DR}; rows = []
    for n in DR:
        sh = SH[n]; e = np.repeat(sh['e'][:, None], 20, 1); nu = sh['nu']; g = nu-e; V = np.interp(sh['r'], VK, VS)[:, None]; g_ = np.mean(list(r.values())); K = D*sh['PH']/sh['S']; sg = np.sign(sh['eps'])
        for lab, m in (('F', np.ones_like(e)), ('true e^2', np.clip(e**2/V/g_, 1, 4)), ('present nu^2', np.clip(nu**2/V/g_, 1, 4))):
            a = sh['S']/(sh['S']+(m-1)*sh['R']); w = m > 1; row = dict(rule=lab, drive=n, pull_kept=(a*K*g*sg).sum()/(K*g*sg).sum(), pull_deg=(a*K*g*sg).sum(0).mean(), s_error_push=(a*K*e*sg).sum(0).mean())
            if w.any(): row.update(same_sign_e_g_weakened=(e*g > 0)[w].mean(), same_sign_e_g_kept=(e*g > 0)[~w].mean())
            rows.append(row)
    d = pd.DataFrame(rows); d.to_csv(RES/'cause_nu_against_e.csv', index=False, float_format='%.6g')
    for c in ('pull_kept', 'pull_deg', 's_error_push', 'same_sign_e_g_weakened', 'same_sign_e_g_kept'): print(c); print(show(d, c, ('rule',)).round(3).to_string())
