"""Test of subtracting the s error that repeats with place and direction. Fixed BEFORE any map was built or any filter was run with one (28 Dec 2026). ONE test: if the main arm fails, the fixed filter F stays.
Already seen: kit matching tables (neighbours within 25 cm and 15 deg of OTHER route groups lower the residual RMSE .2112 -> .1880 on the 73 % of packets that have neighbours) and all of Stage A. Exploratory: same eight drives, one corridor.
e = s - station model at the REFERENCE pose, valid packets only. Map b(x, y, psi), x-y relative to the anchor, 360 deg heading.
Estimator: Gaussian kernel (h_xy, h_psi). Per training drive kernel mean m_d with weight sum W_d, a_d = W_d/(W_d+3); mean over the drives of a route group with weights a_d, a_g = mean a_d; b = sum a_g m_g/(sum a_g + lam): shrinks to 0 where few groups have been.
Leave one route group out: the map for a drive is made from the other five groups only (Loop with B, Zigzag with c2orig stay together). h_xy, h_psi, lam are picked INSIDE the five training groups by leave-one-group-out residual RMSE (groups equal, every packet counted, b = 0 included).
Grid 5 cm x 5 cm x 5 deg, trilinear, no correction outside the grid.
Main arm MAP: filter F unchanged (kappa sweep, V_s, gate, starts), measurement model h + b at the filter's OWN state, derivative = derivative of h + b (x, y, psi). The reference pose is used only to build the map from the other drives."""
HXY = (.15, .25, .35); HPSI = (10., 15., 25.); LAMB = (.5, 1., 2.)
CRIT = dict(gain_median_deg=.20, groups_better=5, harm_median_cm=1.)      # same as Stage A, 1 s grid, start-paired median -> drive -> group
# No verdict, for the reason only:
#   MAP value only     derivative of the station model kept (no derivative of b)
#   MAP place only     map without heading;  MAP axis: heading folded at 180 deg
#   MAP true pose      the held-out map read at the reference pose (value only): is the pose error of the filter the obstacle?
#   MAP own drive too  map from all eight drives, the scored one included: what the map form can reach when it has seen the answer
#   MAP moved          held-out map moved by 20 random offsets in x and heading: gain of a map that does not belong to the place
#   REMOVE a           s with the share a of its TRUE residual removed, a = .1 .25 .5 .75 1: how much must go before the heading gains .20 deg?
# Bridge from residual to heading, before and after the map, at the reference pose: residual RMSE; heading pull = sum(H e/V)/sum(H^2/V) over 60 s windows (deg, rms over windows), the constant heading error that the residual would write into a filter over that time.
ALPHA = (.1, .25, .5, .75, 1.); MOVES = 20; WIN = 60.
