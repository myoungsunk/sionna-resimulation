"""Use only the measured-data branch of worlds.py. Simulation fields and ray-tracing residuals are never used by common.get or the EKF."""
from kapset import *
M=Data()
C22=calibrate(range(22),M)
FS=fit_s(M,range(22),'visit')
FR=fit_r(range(22),C22['b0'],C22['b1'])

