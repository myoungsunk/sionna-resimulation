"""checks: (1) the generator's fitting data and the filter input are the PRIMARY-calibrated s; (2) lengths of the 48 development routes from the route code"""
import sys; sys.path.insert(0, __import__('os').environ['RERUN_CODE'])
import run48; from run48 import *
for r in SPL: q=gen.meas(r); a,b=10**(q.P_A/10),10**(q.P_B/10); print(r,'max |s(generator fit data) - s(filter input)|',np.nanmax(abs((a-b)/(a+b)-q.s)), 'win s',np.diff(gen.inputs(r)['win'])[0].round())
print('PO.s_PRIMARY used for stations; C6 V_s reproduced', abs(calibrate(PO.s_PRIMARY.values,PK.pose_row.values,PK.s.values)[1]-VS6).max())
d=[mr.build('dev',b,f)[0][-1,0] for b in range(6) for f in mr.FAMS]; print('48 routes s: min/median/mean/max',np.round([min(d),np.median(d),np.mean(d),max(d)],0))
