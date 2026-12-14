import os
BASE = os.path.dirname(os.path.abspath(__file__))

import json, os, sys, v7_design as V
CFG={'baseline 8/4':(8.0,4.0),'low 4/2':(4.0,2.0),'high 12/8':(12.0,8.0),'m6s4':(6.0,4.0),'m7s4':(7.0,4.0),'m6s3':(6.0,3.0)}
path=os.path.join(BASE, 'sens_bias.json')
out=json.load(open(path)) if os.path.exists(path) else {}
for label in sys.argv[1:]:
    m,sd=CFG[label]
    V.BIAS_M, V.BIAS_SD = m, sd
    o=V.run(reps=200,lam=0.0,lam_city=0.0,cal=None,seed=301)
    st=V.summarise(o)
    rec={}
    for k in ('temporal_30','definitional_30','empty_30','temporal_50','definitional_50'):
        rec[k]=round(st[k]['median'],3)
    rec['rank_temporal_under1']=round(100*st['rank']['under 1']['inversion'],1)
    rec['rank_def_under1']=round(100*st['rank_definitional']['under 1']['inversion'],1)
    rec['rank_n']=int(st['rank']['under 1']['n'])
    rec['band']=round(100*st['band']['rate'],1)
    out[label]=rec
    json.dump(out,open(path,'w'),indent=1)
    print(label, json.dumps(rec), flush=True)
