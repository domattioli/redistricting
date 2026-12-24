"""My own fake source trees against a given sync script. usage: attack.py <script>"""
import os, sys, shutil, subprocess, tempfile, json, hashlib, pathlib, resource
S=pathlib.Path(sys.argv[1]); C='<meta charset="utf-8">'
ENV={**os.environ,"GIT_CONFIG_GLOBAL":os.devnull,"GIT_CONFIG_NOSYSTEM":"1",**{f"GIT_{w}_{k}":"a@b" for w in("AUTHOR","COMMITTER") for k in("NAME","EMAIL")}}
def g(d,*a): return subprocess.run(["git","-C",str(d),*a],env=ENV,capture_output=True,text=True)
def mk(git=True,parent=None):
    t=pathlib.Path(tempfile.mkdtemp(dir=sys.argv[2])); src=(parent or t)/"up"; repo=t/"repo"
    F={"research/redistricting_toy/page.html":C+'/*ENGINE*/fetch("data/us_sizefn.json")fetch(`data/${abbr}.json`)fetch("data/national.json")fetch("data/us.json")',
       "research/redistricting_toy/engine/engine.js":"E","research/redistricting_toy/data/PA.json":"new","research/redistricting_toy/data/OH.json":"new",
       "research/redistricting_draw/draw.html":C+"fetch('regions/' + q)fetch('../redistricting_toy/data/' + q)fetch('layers/' + q)",
       "research/redistricting_draw/layers/PA.json":"new","research/redistricting_draw/regions/PA.json":"new",
       "research/redistricting_regions/regions.html":C,"redistricting/a.py":"new","tests/test_redistricting.py":"new","docs/REDISTRICTING.md":"new"}
    for n,x in F.items(): p=src/n; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(x)
    for n in ("site/data/PA.json","site/data/OH.json","site/data/TX.json","site/data/layers/PA.json","site/data/regions/PA.json","site/draw/index.html","redistricting/a.py","redistricting/b.py","site/SYNC.json"):
        p=repo/n; p.parent.mkdir(parents=True,exist_ok=True); p.write_text("old")
    (repo/"scripts").mkdir(); shutil.copy(S,repo/"scripts/sync_from_research.py")
    if git: g(src,"init","-q"); g(src,"add","-A"); g(src,"commit","-qm","x")
    return t,src,repo
def snap(r): return {str(p.relative_to(r)):hashlib.md5(p.read_bytes()).hexdigest() for p in r.rglob("*") if p.is_file()}
def run(repo,*a,pre=None,env=ENV,cwd=None): return subprocess.run([sys.executable,str(repo/"scripts/sync_from_research.py"),*map(str,a)],env=env,capture_output=True,text=True,preexec_fn=pre,cwd=cwd)
def case(name,prep=None,args=None,git=True,pre=None,env=ENV,cwd=None,after=None):
    t,src,repo=mk(git); 
    if prep: prep(t,src,repo)
    b=snap(repo); r=run(repo,*(args(src) if args else [src]),pre=pre,env=env,cwd=cwd and cwd(t)); a=snap(repo)
    d=sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k)); sj=(repo/"site/SYNC.json").read_text()[:200].replace("\n","") if (repo/"site/SYNC.json").exists() else None
    print(f"{name:44s} exit {r.returncode} files changed {len(d):2d} | {(r.stderr.strip().splitlines() or [''])[-1][:110]}"+(f" | SYNC {sj}" if after else ""))
rm=lambda n:(lambda t,s,r: shutil.rmtree(s/n) if (s/n).is_dir() else (s/n).unlink())
def empty(n):
    def f(t,s,r): shutil.rmtree(s/n); (s/n).mkdir()
    return f
case("good run",after=1)
case("option before path",args=lambda s:["--dry-run",s]); case("option after path",args=lambda s:[s,"--dry-run"]); case("option twice",args=lambda s:["--dry-run",s,"--dry-run"])
for o in ("--dryrun","-n","-dry-run","--","--dry-run ","--DRY-RUN","-h",""): case(f"option {o!r} after path",args=lambda s,o=o:[s,o]); 
case("only -h",args=lambda s:["-h"]); case("--help alone",args=lambda s:["--help"])
for n in ("research/redistricting_toy/data","redistricting","research/redistricting_draw/layers","research/redistricting_draw/regions"): case("missing "+n,rm(n)); case("empty "+n,empty(n))
def onlypyc(t,s,r): shutil.rmtree(s/"redistricting"); (s/"redistricting/__pycache__").mkdir(parents=True); (s/"redistricting/__pycache__/a.py").write_text("x")
case("package holds only __pycache__",onlypyc)
case("partial data folder (1 of 2 files)",rm("research/redistricting_toy/data/OH.json"))
case("source not in git",git=False,after=1)
def unborn(t,s,r): g(s,"init","-q")
case("git repository without a commit",unborn,git=False,after=1)
def inparent(t,s,r): g(t,"init","-q"); (t/"z").write_text("z"); g(t,"add","z"); g(t,"commit","-qm","other project"); 
case("non-git source inside another git repository",inparent,git=False,after=1)
def badidx(t,s,r): (s/"redistricting/a.py").write_text("edited"); (s/".git/index").write_bytes(b"garbage")
case("dirty source, broken git index",badidx,after=1)
def dirty(t,s,r): (s/"redistricting/a.py").write_text("edited")
case("dirty source",dirty,after=1)
def untracked(t,s,r): (s/"research/redistricting_draw/layers/NY.json").write_text("x")
case("untracked new layer",untracked,after=1)
case("git not on PATH",env={**ENV,"PATH":"/nonexistent"})
def nodir(t,s,r): shutil.rmtree(r/"site/data/regions"); (r/"site/data/regions").write_text("a file where a folder belongs")
case("destination folder is a file",nodir)
def adir(t,s,r): (r/"site/draw/index.html").unlink(); (r/"site/draw/index.html").mkdir()
case("destination file is a folder",adir)
def lim(): resource.setrlimit(resource.RLIMIT_FSIZE,(20000,20000))
def bigmid(t,s,r): (s/"research/redistricting_draw/regions/PA.json").write_text("x"*30000); g(s,"commit","-qam","y")
case("write error in the middle (30 kB file, 20 kB limit)",bigmid,pre=lim,after=1)
def sub(t,s,r): (s/"redistricting/sub").mkdir(); (s/"redistricting/sub/m.py").write_text("x"); g(s,"add","-A"); g(s,"commit","-qm","y")
t,src,repo=mk(); sub(t,src,repo); r=run(repo,src); print("nested module redistricting/sub/m.py copied:",(repo/"redistricting/sub/m.py").exists(),"exit",r.returncode)
t,src,repo=mk(); r=run(repo,"up",cwd=t); print("relative path: exit",r.returncode,(repo/"site/data/PA.json").read_text())
t,src,repo=mk(); d=run(repo,src,"--dry-run"); r=run(repo,src); r2=run(repo,src); print("dry predicts real:",d.stdout.replace("[dry run] ","")==r.stdout,"| second run:",[l for l in r2.stdout.splitlines() if ":" in l])
