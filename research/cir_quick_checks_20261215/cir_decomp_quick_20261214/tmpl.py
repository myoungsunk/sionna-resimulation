import pickle,numpy as np
D=pickle.load(open('cir_C2.pkl','rb')); R=D['R']; U=16
def seg(q,pre=16,n=64):
    i0=int(np.floor(q['fp'])); s=q['c'][i0-pre:i0-pre+n]/q['rxpacc']
    S=np.fft.fft(s); Z=np.zeros(n*U,complex); h=n//2; Z[:h]=S[:h]; Z[-h:]=S[-h:]; return np.fft.ifft(Z)*U, i0-pre   # fine grid, start tap
def align(f):
    m=np.abs(f); # first local max above 50% of global max within first 40 taps
    pk=None
    for k in range(1,len(m)-1):
        if m[k]>=m[k-1] and m[k]>=m[k+1] and m[k]>0.5*m[:40*U].max(): pk=k; break
    le=np.where(m[:pk]<0.5*m[pk])[0][-1]   # 50% leading-edge crossing
    return pk,le
near=[r for r in R if abs(r['dx'])<0.4]
print('near txns',len(near))
A=[];Imfrac=[]
for r in near:
    for q in r['P']:
        f,_=seg(q); pk,le=align(f); f=f*np.exp(-1j*np.angle(f[pk]))/abs(f[pk])
        A.append(np.roll(f,8*U-le))     # 50% crossing at 8 taps
A=np.array(A); g=A.mean(0); print('probes',len(A))
m=np.abs(g); pk=np.argmax(m[:20*U]); print('peak at tap %.2f (50%% edge at 8.00)'%(pk/U), 'imag/real at peak region', np.round(np.abs(g.imag[pk-U:pk+U]).max()/abs(g.real[pk]),3))
for k in range(4*U,int(pk+8*U),U//2): print('%.1f'%(k/U), '%.3f'%g.real[k], '%.3f'%g.imag[k], '%.3f'%m[k])
# symmetric template from the leading half (mirror about the peak)
gs=g.real.copy(); L=gs[:pk+1]; sym=np.zeros_like(gs); sym[:pk+1]=L; n2=min(pk,len(gs)-pk-1); sym[pk:pk+n2+1]=L[::-1][:n2+1]
w=np.abs(np.arange(len(gs))-pk)/U; sym[w>6]=0
pickle.dump(dict(g=g,gsym=sym,pk=pk,U=U),open('tmpl.pkl','wb'))
# FWHM
hm=np.where(m>0.5*m[pk])[0]; print('FWHM of mean (taps)', (hm[hm>pk-3*U].min(), hm[hm<pk+5*U].max()), 'width %.2f'%((hm[hm<pk+5*U].max()-hm[hm>pk-3*U].min())/U))
hs=np.where(sym>0.5*sym[pk])[0]; print('FWHM sym %.2f taps'%((hs.max()-hs.min())/U))
