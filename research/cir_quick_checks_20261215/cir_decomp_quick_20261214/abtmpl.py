import sys,glob,zlib,pickle,numpy as np,pandas as pd
U=16
def seg(c,fp,rxpacc,pre=16,n=64):
    i0=int(np.floor(fp)); s=c[i0-pre:i0-pre+n]/rxpacc
    S=np.fft.fft(s); Z=np.zeros(n*U,complex); h=n//2; Z[:h]=S[:h]; Z[-h:]=S[-h:]; return np.fft.ifft(Z)*U
def align(f):
    m=np.abs(f); pk=None
    for k in range(1,len(m)-1):
        if m[k]>=m[k-1] and m[k]>=m[k+1] and m[k]>0.5*m[:40*U].max(): pk=k; break
    le=np.where(m[:pk]<0.5*m[pk])[0][-1]; return pk,le
def build(root,label):
    A=[];meta=[]
    for d in sorted(glob.glob(root+'/2026*')):
        rx=pd.read_csv(d+'/rx_records.csv'); raw=open(d+'/cir_iq.bin','rb').read()
        rx=rx[(rx.cir_crc_ok==True)&(rx.cir_offset>=0)&(rx.cir_bytes==3968)]
        for _,r in rx.iterrows():
            blob=raw[int(r.cir_offset):int(r.cir_offset)+3968]
            if zlib.crc32(blob)&0xffffffff!=int(r.cir_crc): continue
            a=np.frombuffer(blob,'<i2').astype(float); c=a[0::2]+1j*a[1::2]
            f=seg(c,r.fp_index,r.rxpacc); pk,le=align(f); f=f*np.exp(-1j*np.angle(f[pk]))/abs(f[pk])
            A.append(np.roll(f,8*U-le)); meta.append((d.split('_')[-1],r.type,r.ctrl))
    A=np.array(A); g=A.mean(0); m=np.abs(g); pk=np.argmax(m[:20*U])
    hm=np.where(m>0.5*m[pk])[0]; fw=(hm[hm<pk+5*U].max()-hm[hm>pk-3*U].min())/U
    gr=(g*np.exp(-1j*np.angle(g[pk]))).real/abs(g[pk])
    print(label,'probes',len(A),'FWHM %.2f taps'%fw,'peak tap %.2f'%(pk/U))
    print('  real(g) at peak+k taps:',' '.join('%+.0f:%.2f'%(k,gr[pk+int(k*U)]) for k in (-2,-1,1,2,3,4,5)))
    print('  |g| at peak+k:',' '.join('%+.0f:%.2f'%(k,m[pk+int(k*U)]/m[pk]) for k in (1,2,3,4,5)))
    # spread between probes: rms deviation from mean near peak window
    w=slice(pk-3*U,pk+6*U); dev=np.sqrt(np.mean(np.abs(A[:,w]-g[w])**2,1)); print('  per-probe rms dev from mean (peak window) median %.3f'%np.median(dev))
    return dict(g=gr,gc=g,pk=pk,U=U,sup=6.0,n=len(A))
T={}
T['abs']=build('/home/user/dl/rflp/ab','absorber-25cm')
T['refl']=build('/home/user/dl/rflp/ab/refl','reflection-25cm')
C=pickle.load(open('tmpl.pkl','rb')); g=C['g']; pk=C['pk']; gr=(g*np.exp(-1j*np.angle(g[pk]))).real/abs(g[pk])
print('C2 drive mean   real(g):',' '.join('%+.0f:%.2f'%(k,gr[pk+int(k*U)]) for k in (-2,-1,1,2,3,4,5)))
for k in ('abs','refl'): pickle.dump(T[k],open(f'tmpl_{k}.pkl','wb'))
