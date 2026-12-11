"""Paired timing against the preserved pre-change generator on this machine."""
import cProfile
import json
from pathlib import Path
import pstats
from statistics import median,mean
import sys
from time import perf_counter
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'code'))
sys.path.insert(0,str(HERE))
from baseline_cg_tree.sca import grow as before
from baseline_cg_tree.scenes import make_scene as before_scene
from cg_tree.sca import grow as after
from cg_tree.scenes import make_scene
from cg_tree.experiment import write_csv
rows=[]
for scene in ('open','one-wall','narrow'):
    for seed in (42,0,1,2,3,4,5,6,7,8):
        old,new=before_scene(scene,seed),make_scene(scene,seed)
        calls=((before,old),(after,new))
        for fn,s in calls: fn(s.attraction_points,s.seed_nodes,s.seed_parents,method='M2',obstacles=s.obstacles)
        elapsed=[[],[]]; outputs=[None,None]
        for trial in range(3):
            for i in ((seed+trial)%2,1-(seed+trial)%2):
                fn,s=calls[i]
                t=perf_counter()
                outputs[i]=fn(s.attraction_points,s.seed_nodes,s.seed_parents,method='M2',obstacles=s.obstacles)
                elapsed[i].append((perf_counter()-t)*1000)
        for field in ('nodes','parents','batches','remaining_point_indices'):
            np.testing.assert_array_equal(getattr(outputs[0],field),getattr(outputs[1],field))
        a,b=(median(x) for x in elapsed)
        rows.append({'scene':scene,'seed':seed,'before_ms':a,'after_ms':b,'speedup':a/b,
                     **{f'{label}_trial_{i+1}_ms':value for label,values in zip(('before','after'),elapsed) for i,value in enumerate(values)}})
    print(f'{scene}: timing and exact geometry comparison complete',flush=True)
write_csv(HERE/'performance.csv',rows)
summary=[{'scene':scene,'seeds':10,'mean_before_ms':mean(r['before_ms'] for r in rows if r['scene']==scene),
          'mean_after_ms':mean(r['after_ms'] for r in rows if r['scene']==scene)} for scene in ('open','one-wall','narrow')]
for row in summary: row['ratio_of_mean_times']=row['mean_before_ms']/row['mean_after_ms']
write_csv(HERE/'performance_summary.csv',summary)
s=make_scene('narrow',42)
p=cProfile.Profile()
p.runcall(after,s.attraction_points,s.seed_nodes,s.seed_parents,method='M2',obstacles=s.obstacles)
with (HERE/'profile_after.txt').open('w') as f:
    pstats.Stats(p,stream=f).strip_dirs().sort_stats('cumulative').print_stats(20)
print(json.dumps(summary,indent=2))
