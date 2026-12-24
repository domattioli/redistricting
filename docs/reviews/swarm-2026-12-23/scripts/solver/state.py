import json,numpy as np,sys,time
sys.path.insert(0,'/tmp/claude-0/s/074746510438/scratchpad/swarm/solver')
from leads import adj_from, comps, grid
from redistricting.solver import *
from redistricting import solver as S
def load(st):
    d=json.load(open(f'site/data/{st}.json')); 
    if st=='XX': pass
    xy=np.column_stack([d['x'],d['y']]).astype(float); w=np.array(d['pop'],float)
    f=np.array([c['fips'] for c in d['counties']])[np.array(d['cty'])]
    return d,xy,w,f,adj_from(d['edges'],len(w))
