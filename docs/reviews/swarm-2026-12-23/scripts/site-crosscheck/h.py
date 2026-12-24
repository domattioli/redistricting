import functools,http.server,threading,json,os,contextlib
from pathlib import Path
import numpy as np, networkx as nx
WT=Path('/tmp/claude-0/s/074746510438/scratchpad/swarm/solver/xsite/wt')
@contextlib.contextmanager
def chrome():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path='/opt/pw-browsers/chromium'); yield b; b.close()
def serve(site=WT/'site'):
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*a): pass
    s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(site))); threading.Thread(target=s.serve_forever,daemon=True).start()
    return f'http://127.0.0.1:{s.server_address[1]}/'
def data(st): return json.loads((WT/'site/data'/f'{st}.json').read_text())
def measure(labels,d,k):
    p=[0]*k; out=0
    for l,w in zip(labels,d['pop']):
        if 0<=l<k: p[l]+=w
        else: out+=1
    G=nx.empty_graph(d['n']); G.add_edges_from(zip(d['edges'][::2],d['edges'][1::2]))
    L=np.array(labels); pc=[nx.number_connected_components(G.subgraph(np.flatnonzero(L==j).tolist())) for j in range(k)]
    ideal=sum(d['pop'])/k
    return dict(gap=round(100*max(abs(x/ideal-1) for x in p),3),empty=sum(x==0 for x in p),pieces=pc,outside=out)
HOOK="""() => { const run = DistrictEngine.run; window.shown=null; window.stage=null; DistrictEngine.run = (...a) => { const s = run(...a);
 return { next() { const r = s.next(); if (r.value) { window.shown = Array.from(r.value.labels); window.stage = r.value.stage+(r.value.partial?'/partial':''); } return r; } }; };
 const st = DistrictEngine.stats; DistrictEngine.stats = function(p,l,k){ window.scored={labels:Array.from(l),k}; return st.apply(this,arguments); }; }"""
def page(b,url,**o):
    pg=b.new_page(**{'viewport':{'width':1280,'height':900},**o}); pg.errs=[]
    pg.on('pageerror',lambda e: pg.errs.append('pageerror '+str(e))); pg.on('console',lambda m: pg.errs.append(m.text) if m.type=='error' else None)
    pg.goto(url); pg.wait_for_function("document.getElementById('loading').hidden",timeout=60000); return pg
