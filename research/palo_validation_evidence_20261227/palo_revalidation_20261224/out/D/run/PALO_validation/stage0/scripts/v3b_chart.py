from lib import *
import re
t=(KIT/'angle_chart.svg').read_text(encoding='utf8'); al=pd.read_csv(NEW/'all_angles.csv').set_index(['route','signed_tag_deg']).mean_J
names=re.findall(r'<text x="\d+" y="25">(\w+)</text>',t)
for n,p in zip(names,re.findall(r'<polyline points="([^"]+)"',t)):
    q=np.array([list(map(float,z.split(','))) for z in p.split()]); a=(q[:,0]-407.4)/6.28; v=(264-q[:,1])/21.5; print(n,len(q),'angle range',a[[0,-1]].round(2),'max |chart-csv|',max(abs(y-al[n,round(x*2)/2]) for x,y in zip(a,v)))
