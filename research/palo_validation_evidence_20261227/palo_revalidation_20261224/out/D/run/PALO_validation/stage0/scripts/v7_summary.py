from lib import *
F=pd.concat([pd.read_csv(OUT/f'v7_boot_{L}s.csv',keep_default_na=False) for L in (15,30,60,120,240)]); 
for c in ('a','b','point','lo','hi'): F[c]=pd.to_numeric(F[c],errors='coerce')
print('levels, widest CI over block lengths'); lv=F[F.kind=='level'].groupby(['metric','a']).agg(point=('point','first'),lo=('lo','min'),hi=('hi','max')).reset_index(); print(lv[lv.a.isin([0,22.5,-22.5,45,25,-25,-20])].round(3).to_string())
D=F[F.kind=='diff'].groupby(['metric','a','b']).agg(point=('point','first'),lo=('lo','min'),hi=('hi','max'),nblk=('block_s','nunique'),sig_blocks=('lo',lambda x:0)).reset_index().drop(columns='sig_blocks'); D['excludes0_all_blocks']=(D.lo>0)|(D.hi<0); D.to_csv(OUT/'v7_pairs.csv',index=False)
key=[(22.5,-22.5),(25,-25),(25,-22.5),(-25,-22.5),(22.5,-25),(25,-20),(-22.5,-20),(0,22.5),(0,-22.5),(45,-22.5),(45,137.5),(0,45),(45,0)]
sel=[(a,b) in key for a,b in zip(D.a,D.b)]; print(D[sel].round(3).to_string())
print('pairs among 9 candidates that exclude 0 for every block length:'); c=D[D.a.isin(CAND)&D.b.isin(CAND)]; print(c.groupby('metric').excludes0_all_blocks.agg(['sum','size']))
print(F[F.kind=='ratio 45/0'].drop(columns=['kind','a','b']).round(3).to_string())
print(F[F.kind=='P(best of 9)'].pivot_table(index=['metric','block_s'],columns='a',values='point').round(3).to_string())
