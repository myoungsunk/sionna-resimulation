"""What the base station sweep teaches about measured - RT (recipe of sim_validation_20261228/code/worlds.py, unchanged), saved for all scenes."""
import sys; sys.path.insert(0, '/mnt/project-files/sim_validation_20261228/code')
from worlds import *; import scenes
np.savez(scenes.W/'learn.npz', PX=PX, PY=PY, PSI=PSI, ES=ES, ER=ER, CD=CD, nodes=nodes, DS=DS_, ZS=ZS, DR=DR_[np.isfinite(DR_)], ZR=ZR[np.isfinite(DR_)], GS=[GS[k] for k in ('v', 'Lp', 'Lx')], GR=[GR[k] for k in ('v', 'Lp', 'Lx')], SREP=SREP, sig=C22['sig'], b0=C22['b0'], b1=C22['b1'], EDGES=EDGES)
print('s field', GS, 'range field', GR, 'srep', SREP, 'sig', C22['sig'], 'b1', C22['b1'])
