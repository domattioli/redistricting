import sys, os, json, time
part=sys.argv[2]
import http.server, functools, threading, types
PFX="/projects/redistricting/"
def serve(directory, prefix):
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*a,**k): pass
        def translate_path(self,path): return super().translate_path("/"+path[len(prefix):]) if path.startswith(prefix) else "/nonexistent"
    srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(H,directory=directory)); threading.Thread(target=srv.serve_forever,daemon=True).start(); return srv,f"http://127.0.0.1:{srv.server_address[1]}"
vs=types.SimpleNamespace(SITE=sys.argv[1]+"/site",PREFIX=PFX,serve=serve)
from playwright.sync_api import sync_playwright
srv,origin=vs.serve(vs.SITE, vs.PREFIX); base=origin+vs.PREFIX
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium")
    def page(path):
        pg=b.new_page(viewport={"width":1360,"height":1000}); pg.errs=[]
        pg.on("console", lambda m: pg.errs.append("console: "+m.text[:160]) if m.type=="error" else None)
        pg.on("pageerror", lambda e: pg.errs.append("pageerror: "+str(e)[:200]))
        pg.on("response", lambda r: pg.errs.append(f"HTTP {r.status} "+r.url.split(vs.PREFIX)[-1]) if r.status>=400 else None)
        pg.ext=[]; pg.on("request", lambda r: pg.ext.append(r.url) if not r.url.startswith((origin,"data:","blob:")) else None)
        pg.goto(base+path); return pg
    def dedupe(e): return sorted(set(e))
    if part=="states":
        for st in ("CT","AK","CA","NH"):
            pg=page(f"draw/?state={st}"); pg.wait_for_timeout(5000 if st=="CA" else 2500)
            t=pg.query_selector(".ens"); print("draw",st,"errors",dedupe(pg.errs),"| external",dedupe(pg.ext)[:3],"| panel:",(t.inner_text()[:160].replace("\n"," ") if t else None)); pg.close()
        for st in ("CT","AK","OH"):
            pg=page(f"fair-lines/#{st}"); pg.wait_for_timeout(5000)
            t=pg.query_selector(".ens"); print("fair",st,"errors",dedupe(pg.errs),"| panel:",(t.inner_text()[:160].replace("\n"," ") if t else None)); pg.close()
    if part=="panel":
        pg=page("fair-lines/#OH"); pg.wait_for_timeout(5000)
        for g in ("site","census"):
            pg.click(f'[data-ens-g="{g}"]'); pg.wait_for_timeout(800)
            for v in ("plain","county20","nature20","huc20","zip20"):
                pg.click(f'[data-ens-v="{v}"]'); pg.wait_for_timeout(1500)
                tx=pg.query_selector(".ens").inner_text(); chip=pg.query_selector(f'[data-ens-v="{v}"]').get_attribute("title")
                print(g,v,"warned:", "did not agree closely" in tx, "| chip says site only:", "site neighbours only" in chip, "| VRA in panel:", "Voting Rights" in tx)
        pg.click('[data-ens-g="census"]'); pg.wait_for_timeout(1500); print(pg.query_selector(".ens").inner_text()[:1500]); print("errors",dedupe(pg.errs)); pg.query_selector(".ens").screenshot(path=os.path.dirname(os.path.abspath(__file__))+"/panel.png"); pg.close()
        pg=page("regions/"); pg.wait_for_timeout(3000); print("regions errors",dedupe(pg.errs)); pg.close()
        pg=page("sci-states/"); pg.wait_for_timeout(3000); print("sci-states errors",dedupe(pg.errs), pg.title()); pg.close()
    b.close()
