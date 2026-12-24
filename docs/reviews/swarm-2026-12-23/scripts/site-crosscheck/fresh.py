from h import *
import sys,time
u=serve()
JS="""async ([k,clock]) => { Date.now=()=>clock; const $=i=>document.getElementById(i), g=$('btnGen'); window.tries=[];
 if(!window.hooked){window.hooked=1; const run=DistrictEngine.run; DistrictEngine.run=(...a)=>{const s=run(...a); return {next(){const r=s.next(); if(r.value&&r.value.stage==='done') window.tries.push(+r.value.stats.maxAbsDevPct.toFixed(2)); return r;}}};
  const st=DistrictEngine.stats; DistrictEngine.stats=function(p,l,kk){window.scored={labels:Array.from(l),k:kk}; return st.apply(this,arguments);}}
 const now=()=>parseInt($('kOut').textContent); let clicked=false; const t0=performance.now();
 while(now()!==k){ $(now()<k?'kPlus':'kMinus').click(); clicked=true; }
 if(!clicked) g.click();
 do { await new Promise(r=>setTimeout(r,5)); } while(g.textContent.includes('Stop'));
 return {labels:window.scored.labels,k:window.scored.k,tries:window.tries,ms:performance.now()-t0}; }"""
with chrome() as b:
    for st,ks in [a.split(':') for a in sys.argv[2:]]:
        d=data(st); pg=page(b,u+'fair-lines/#'+st,reduced_motion='reduce')
        for k in map(int,ks.split(',')):
            fin=[];worse=0;t=[];ns=[];emp=0
            for c in range(1000,1000+int(sys.argv[1])):
                r=pg.evaluate(JS,[k,c]); assert r['k']==k; m=measure(r['labels'],d,k); fin.append(m['gap']); t.append(r['ms']); ns.append(len(r['tries'])); emp+=m['empty']>0
                worse+=min(r['tries'])+.005<m['gap']
                if m['empty'] and emp<=2: print('   ',st,k,'clock',c,'tries',r['tries'],'final',m['gap'],'empty',m['empty'])
            print(st,'k',k,'runs',len(fin),'final gap>5%:',sum(f>5 for f in fin),'with empty district:',emp,'ended worse than an earlier try:',worse,'starts mean %.1f max %d'%(np.mean(ns),max(ns)),'ms median %.0f max %.0f'%(np.median(t),max(t)),pg.errs[:1],flush=True)
        pg.close()
