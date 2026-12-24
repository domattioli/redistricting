from h import *
import sys
u=serve()
def state(pg): return dict(pick=pg.input_value('#statePick'),title=pg.inner_text('#stateTitle'),kick=pg.text_content('#stateKicker')[:60],k=pg.text_content('#kOut'),map=pg.text_content('#mapState'),dev=pg.text_content('#kvDev'),lc=pg.text_content('#lcOut')[:60],slider=pg.input_value('#lcSlider'),btn=pg.inner_text('#btnGen'),loading=pg.evaluate("document.getElementById('loading').hidden?'':document.getElementById('loading').textContent"),hash=pg.evaluate('location.hash'),err=pg.errs[:2])
def scen(name,f,hold='OH'):
    held=[]; pg=page(b,u+'fair-lines/#RI'); pg.evaluate(HOOK); pg.route(f'**/data/{hold}.json',lambda r: held.append(r))
    try: f(pg,held); pg.wait_for_timeout(1200); s=state(pg); sc=pg.evaluate('window.scored'); print(name,s,'scored n',sc and len(sc['labels']),'k',sc and sc['k'],flush=True)
    except Exception as e: print(name,'EXC',str(e)[:200])
    pg.close()
def go(pg,held):
    for r in held: r.continue_()
def pick(pg,s): pg.select_option('#statePick',s)
def slide(pg,v): pg.evaluate("v=>{const s=document.getElementById('lcSlider');s.value=v;s.dispatchEvent(new Event('input'));s.dispatchEvent(new Event('change'))}",v)
with chrome() as b:
    def a(pg,h): pick(pg,'OH'); pg.evaluate("document.getElementById('kPlus').click()"); pg.wait_for_timeout(200); go(pg,h)
    scen('seat+ during download',a)
    def a(pg,h): pick(pg,'OH'); slide(pg,40); pg.wait_for_timeout(1500); go(pg,h)
    scen('slider during download',a)
    def a(pg,h): pick(pg,'OH'); slide(pg,40); go(pg,h)
    scen('slider then load at once',a)
    def a(pg,h): pick(pg,'OH'); pick(pg,'WY'); pg.wait_for_timeout(300); h[0].abort()
    scen('late failure of an old choice',a)
    def a(pg,h): pick(pg,'OH'); pg.wait_for_timeout(100); h[0].abort()
    scen('failure of the current choice',a)
    def a(pg,h): pick(pg,'OH'); pick(pg,'WY'); pick(pg,'OH'); pg.wait_for_timeout(100); go(pg,h)
    scen('A B A',a)
    def a(pg,h): pick(pg,'OH'); pick(pg,'WY'); pick(pg,'RI'); go(pg,h)
    scen('A B then back',a)
    def a(pg,h): pick(pg,'OH'); pg.evaluate("location.hash='#NV'"); pg.wait_for_timeout(400); go(pg,h)
    scen('hash change during download',a)
    def a(pg,h): pick(pg,'OH'); pg.evaluate("document.getElementById('btnPaint').click()"); pg.wait_for_timeout(50); go(pg,h)
    scen('paint mode during download',a)
    # fail, then retry the same state
    def a(pg,h):
        pick(pg,'OH'); pg.wait_for_timeout(100); h[0].abort(); pg.wait_for_timeout(200); pick(pg,'WY'); pg.wait_for_timeout(300); pick(pg,'OH'); pg.wait_for_timeout(100); h[-1].continue_()
    scen('fail, leave, come back',a)
