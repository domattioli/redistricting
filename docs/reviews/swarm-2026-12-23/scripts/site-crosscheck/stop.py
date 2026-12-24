from h import *
u=serve()
with chrome() as b:
    for st in('NM','HI','NV'):
        d=data(st); 
        for wait in(0,20,120,250,400,700,1200):
            pg=page(b,u+'fair-lines/#'+st); pg.evaluate(HOOK); pg.evaluate("()=>{Date.now=()=>1000}")
            pg.evaluate("w=>new Promise(r=>{const g=document.getElementById('btnGen');g.click();setTimeout(()=>{window.wasRunning=g.textContent.includes('Stop'); if(window.wasRunning)g.click();r()},w)})",wait)
            pg.wait_for_timeout(150)
            sc=pg.evaluate("window.scored"); k=d['seats']; stage=pg.evaluate("window.stage"); run=pg.evaluate('window.wasRunning')
            shown=pg.evaluate("window.shown") 
            m=measure(sc['labels'],d,k) if sc else None
            print(st,wait,'running',run,'stage',stage,'| dev',pg.text_content('#kvDev'),'contig',pg.text_content('#kvContig'),'state',pg.text_content('#mapState'),'| recount',m and (m['gap'],m['empty'],all(x==1 for x in m['pieces']),m['outside']),'scored is shown',bool(sc and shown and sc['labels']==shown),'errs',pg.errs[:2],flush=True)
            pg.close()
    # seat count changed and stopped at once
    for btn in('kMinus','kPlus'):
        d=data('NV'); pg=page(b,u+'fair-lines/#NV'); pg.evaluate(HOOK)
        pg.evaluate("b=>{document.getElementById(b).click();document.getElementById('btnGen').click()}",btn); pg.wait_for_timeout(200)
        sc=pg.evaluate("window.scored"); print(btn,'k',sc and sc['k'],'labels',sc and sorted(set(sc['labels'])),pg.text_content('#kOut'),pg.text_content('#kvDev'),pg.text_content('#kvContig'),pg.errs[:2]); pg.close()
