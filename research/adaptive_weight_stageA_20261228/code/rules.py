"""Comparisons and criteria, fixed BEFORE any branch, ceiling, decomposition or 5 s model result was computed (28 Dec 2026).
Already seen by everyone: every table of the kit (F, both, Qaxis, Qdir, Qhist, constants, online kappas, one-step gains of the Q arms). So this stage is exploratory, not a confirmation.
Independent unit = route group (6): Loop = Loop + B, Zigzag = Zigzag + c2orig, b_seam055, c2a, c2s, c2t. Seeds and overlapping windows are NOT independent samples.
Aggregation of a whole-drive value: paired difference per start -> median of 20 starts -> mean over the drives of a group -> 6 group values. Heading and position RMSE on the 1 s grid (score1s.py)."""
M = (1., 1.5, 2., 4.)                       # variance multiplier of ONE s update; every later update of the branch follows F
HOR = (5, 15, 30, 60)                       # L_H = mean over tau = 1..H s of wrap(psi_est - psi_ref)^2, state = last motion tick at or before t+tau. 5 main, 15 secondary, 30/60 only to follow the reversal
F = dict(jac='exact', zupt=None, kappa='sweep', gate='nominal S (m = 1), 10.83')
CRIT = dict(gain_median_deg=.20, groups_better=5, harm_median_cm=1.)     # draft of the plan carried over to 6 groups: median gain >= .20, >= 5 of 6 groups > 0, median position harm <= 1 cm
# A2  RF features add predictive value if the held-out loss (log q + e^2/q) of Qhist+RF is below that of Qhist in >= 5 of 6 groups AND lower on average by >= .01.
# A3  "weakening hurts at once" if the group mean of D0(m) is < 0 in >= 5 of 6 groups. alpha formula checked against the filter: max error < 1e-9 deg.
# A4  same count for D5 and D15, for m = 1.5, 2, 4 over all epochs and for the multiplier Qhist really used on the epochs it weakened. Then: in how many groups does the sign of D_H agree with the whole-drive gain of Qhist?
# Ceilings (reference and future known, so not usable in a real filter):
#   O5, O15    at every s epoch, from the state of the policy itself, take the m with the smallest L5 (L15) computed with the true future; per start
#   O5shared   the same, one m for all 20 starts (mean of L5 over the starts)
#   Orest      the same with the heading error over the whole rest of the drive (cannot end worse than F on this sum); per start and shared
#   U5in       the 5 s model fitted on all 6 groups and replayed on the same 6 (what the inputs can express at best with this model form)
#   Reading: Orest is a LOWER bound of the true optimum over m schedules (step-by-step choice), not an upper bound. If O5shared < .20 the 5 s target cannot reach the criterion; if Orest < .20 as well, nothing found here can.
# A5  (i) hybrid start after a weakened update: only psi / only bg / only x,y,br / only P taken from the weakened branch, the rest from F, then F rules. Sum of the four against the full branch.
#     (ii) channels of the heading difference: propagation through the bias, later range updates, later s updates.
#     (iii) whole drives with m of Qhist applied only to: the state gain (P updated as F), P (state gain as F), and the rows psi, bg, x-y-br of the state gain.
# A6  U5: weighted ridge on standardised inputs and target, one model per m for D5 (heading) and for the change of position MSE over 5 s; groups weighted equally; penalty from {.01, .1, 1} by leave-one-group-out error INSIDE the training groups;
#     PCHIP over log m, grid 1..4 step .01, largest predicted gain among m with predicted position loss <= 0, smallest m on ties, m = 1 if no positive gain or any input beyond 4 SD of training. Inputs from the shadow filter F, before the s update.
BASE_IN = ['x', 'y', 'r', 'log1p rate', 'cos2', 'sin2', 'cos4', 'sin4', 'cos1', 'sin1', 'log lagged NIS']                                    # = Qhist
U5_IN = BASE_IN+['log Ppsi', 'corr psi-bg', 'corr psi-x', 'corr psi-y', 'expected drop of Ppsi', 'sign consistency of past innovations', 'time since last valid s']
RF_IN = ['fpA-rxA', 'fpB-rxB', 'level rxA+rxB', 'late/first A', 'late/first B', 'first-path SNR (min)', 'repeat difference same port', 'noise']   # current packet; the port difference itself (= s) is left out
LAM = (.01, .1, 1.)
ARMS = ['F', 'both', 'Qhist', 'Chist', 'U5', 'C(U5)', 'U5-RF', 'C(U5-RF)']                                                                     # C(.) = constant with the same mean 1/m in the training groups
MAIN = ('U5', 'F'); SECOND = [('U5', 'both'), ('U5', 'C(U5)'), ('U5', 'Qhist'), ('U5-RF', 'F'), ('U5-RF', 'U5')]; SHUFFLE = 20                # order control: m of U5 permuted inside range (3) x rate (2) cells of the drive
# kappa is reported apart: rows sweep / online / online with the 30 s floor (valid s only, definition of 28 Dec 20:19); gains against F of the SAME row.
# Side checks without a verdict: log cut in half gives the same first half; packet time moved by +45 ms (middle of the three receptions) and +100 ms (packet complete).
