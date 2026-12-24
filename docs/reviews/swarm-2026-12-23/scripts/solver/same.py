from state import *
import importlib.util,glob,sys
def mod(p,n):
    s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); sys.modules[n]=m; s.loader.exec_module(m); return m
A,B=mod(sys.argv[1],'sa'),mod(sys.argv[2],'sb'); same=diff=0
for f in sorted(glob.glob('site/data/[A-Z][A-Z].json')):
    st=f[-7:-5]; d=json.load(open(f))
    if 'x' not in d or d['seats']<2 : continue
    if (d['n']>9000)!=(sys.argv[3]=='big'): continue
    d,xy,w,cty,adj=load(st)
    for init in(['rcb'] if sys.argv[3]=='big' else ['rcb','random']):
        kw=dict(county=cty,seed=int(d['fips']),init=init)
        e=np.array_equal(A.partition(xy,w,d['seats'],adj,**kw).labels,B.partition(xy,w,d['seats'],adj,**kw).labels); same+=e; diff+=not e
        if not e: print('DIFF',st,init)
print(sys.argv[3],'same',same,'diff',diff)
