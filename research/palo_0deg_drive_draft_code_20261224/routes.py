# Route geometry for the 0-deg field draft. Frame: P001 = C6 drive frame (m, +x corridor ahead, +y left, yaw CCW+).
import math, numpy as np
ANCHOR=(3.31091,0.00989)
TURN_BAD={'S1':(3.0,.25),'S2':(5.3,-.4),'S3':(5.8,.4)}          # no in-place turn within 0.5 m; S1, S2 from the PC sessions, S3 = where C2 R13 stopped turning (added here)
DIAG={'A+':(.14,.19),'A-':(.14,-.19),'B':(3.78,-.31),'C':(4.4,-.05),'d1':(2.8,-.4),'d2':(1.2,-.1),'d3':(5.6,.2),'d4':(5.5,.23),'C2':(4.65,-.15),'C3':(4.82,-.31),'B2':(3.86,-.38),'A2':(.2,.25),'A2-':(.2,-.25)}
XL,XR,YT,YB=.36,6.36,.30,-.42      # XR = last calibrated station (P022); top lane on the y +0.3 line that A1 drove to x 6.87
XS=4.57                            # tile centre; from here to XR the return lane runs on the centre line (stations swept there), 0.40 m from S2
LAPS,CIRCS=1,1
def loop(cw,laps=LAPS):
    c=[(XL,YT),(XR,YT),(XR,0),(XS,0),(XS,YB),(XL,YB)]
    return [(0,0),(XL,0)]+(c if cw else c[::-1])*laps+[(XL,0)]
LOOP_OLD=[(0,0),(1.3,0)]+[(1.3,.4),(5.3,.4),(5.3,-.4),(1.3,-.4)]*3+[(1.3,.4)]
ZIG_OLD=[(0,0),(.8,-.4),(1.8,.4),(2.8,-.4),(3.8,.4),(4.8,-.4),(5.8,.4)]
# Zigzag circuit: out on one zigzag, across the bad floor (x 4.3-5.9) on straight lanes, back on a second zigzag shifted by about 1 m
CIRC=[(.70,0),(1.10,.40),(1.80,-.30),(2.45,.35),(3.15,-.34),(3.82,YT),(XR,YT),(XR,0),(3.83,0),(3.50,.32),(2.72,-.37),(1.95,.38),(1.12,-.38),(.70,0)]
RC=CIRC[::-1]
R={
 'LF':dict(name='Loop 정방향',pts=loop(True),score=(1,None)),
 'LR':dict(name='Loop 역방향',pts=loop(False),score=(1,None)),
 'ZF':dict(name='Zigzag 정방향',pts=[(0,0)]+CIRC+CIRC[1:]*(CIRCS-1),score=(1,None)),
 'ZR':dict(name='Zigzag 역방향',pts=[(0,0)]+RC+RC[1:]*(CIRCS-1),score=(1,None)),
}
OLD={'LF0':dict(name='기존 Loop 정',pts=LOOP_OLD),'LR0':dict(name='기존 Loop 역',pts=LOOP_OLD[:0:-1]),
     'ZF0':dict(name='기존 Zigzag 정',pts=ZIG_OLD),'ZR0':dict(name='기존 Zigzag 역',pts=ZIG_OLD[::-1])}
def wrap(a): return (a+180)%360-180
def table(pts,h0=0.):
    """rows: i,x,y,heading_in,turn,heading_out,leg"""
    out=[];h=h0
    for i,(x,y) in enumerate(pts):
        if i+1<len(pts):
            dx,dy=pts[i+1][0]-x,pts[i+1][1]-y; ho=math.degrees(math.atan2(dy,dx)); L=math.hypot(dx,dy)
        else: ho,L=h,0.
        t=wrap(ho-h)
        out.append((i,x,y,wrap(h),t,wrap(ho),L)); h=ho
    return out
def steps(pts,h0=0.):
    s=[]
    for i,x,y,hi,t,ho,L in table(pts,h0):
        if abs(t)>1e-6:
            n=2 if abs(t)>120 else 1
            s+=[('turn',t/n)]*n
        if L: n=math.ceil(L-1e-9); s+=[('line',L/n)]*n
    return s
def dur(st,v):
    a=dict(a03=35.2,a06=20.5)['a03' if v==.03 else 'a06']; g=3.65
    r=dict(a03=90/17.9,a06=90/21.7)['a03' if v==.03 else 'a06']
    return sum((q*a if k=='line' else abs(q)/r)+g for k,q in st)
