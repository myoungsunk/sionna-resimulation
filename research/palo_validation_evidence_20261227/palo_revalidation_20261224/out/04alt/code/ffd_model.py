import numpy as np
from scipy.ndimage import map_coordinates,spline_filter1d
class FFDModel:
    """cubic B-spline of the FFD grid; derivatives by central difference; clipped (zero x/y slope) outside the grid"""
    def __init__(s,path,use_y=True):
        z=np.load(path); G,s.DX,s.DY=z['G'],z['DX'],z['DY']; s.use_y=use_y
        c=spline_filter1d(G,3,axis=0,mode='nearest'); c=spline_filter1d(c,3,axis=1,mode='nearest'); s.c=spline_filter1d(c,3,axis=2,mode='grid-wrap'); s.np=G.shape[2]
    def val(s,x,y,p):
        i=(np.clip(x,s.DX[0],s.DX[-1])-s.DX[0])/(s.DX[1]-s.DX[0]); j=(np.clip(y,s.DY[0],s.DY[-1])-s.DY[0])/(s.DY[1]-s.DY[0]); k=np.rad2deg(p)%360/(360/s.np)
        return map_coordinates(s.c,[i,j,k],order=3,mode='grid-wrap',prefilter=False)
    def f(s,x,y,p,h=1e-3):
        y=y if s.use_y else 0*y
        d=lambda a,b: (a-b)/(2*h)
        return s.val(x,y,p),d(s.val(x+h,y,p),s.val(x-h,y,p)),(d(s.val(x,y+h,p),s.val(x,y-h,p)) if s.use_y else 0*x),d(s.val(x,y,p+h),s.val(x,y,p-h))
