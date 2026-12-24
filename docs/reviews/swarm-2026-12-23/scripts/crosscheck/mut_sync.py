import subprocess,sys,pathlib
R=pathlib.Path(sys.argv[1]); T=sys.argv[2:]; p=R/"scripts/sync_from_research.py"; s=p.read_text()
M=[("limit off by one","if len(data) > MAX_BYTES","if len(data) >= MAX_BYTES"),
("removal ignores the __pycache__ exception",'not in keep and "__pycache__" not in f.parts:','not in keep:'),
("source __pycache__ files copied",'if not f.is_file() or "__pycache__" in f.parts:','if not f.is_file():'),
("site/data mirrored recursively",'"*.json", dry, recursive=False)','"*.json", dry)'),
("layers mirrored without subfolders",'mirror(draw / sub, ROOT / "site/data" / sub, "*.json", dry)','mirror(draw / sub, ROOT / "site/data" / sub, "*.json", dry, recursive=False)'),
("METHOD.md written in dry run",'(src / "docs/REDISTRICTING.md").read_bytes(), dry)','(src / "docs/REDISTRICTING.md").read_bytes(), False)'),
("SYNC.json written in dry run",'"\\n").encode(), dry)\n\n    print','"\\n").encode(), False)\n\n    print'),
("fetch guard accepts duplicates","assert html.count(old) == 1,","assert html.count(old) >= 1,"),
("added and changed swapped",'stats["changed"].append(str(rel))\n    else','stats["added"].append(str(rel))\n    else'),
("list cut at 5 instead of 15",'stats[k][:15]','stats[k][:5]'),
("removed count hides overflow line",'if len(stats[k]) > 15:','if False:'),
("SYNC.json without final newline",'(json.dumps(meta, indent=2) + "\\n")','json.dumps(meta, indent=2)'),
("dirty check forgets regions",'"research/redistricting_draw", "research/redistricting_regions"','"research/redistricting_draw"'),
("removed files counted but kept",'                    f.unlink()','                    pass'),
("second <meta charset> also gets the config",'CHARSET + CONFIG_SNIPPET, 1)','CHARSET + CONFIG_SNIPPET)'),
("every engine </script not escaped",'engine.replace("</script", "<\\\\/script")','engine'),
("pages read with replaced characters",'with_icon((reg / "regions.html").read_text())','with_icon((reg / "regions.html").read_text(errors="replace").encode("ascii","replace").decode())'),
("test file not synced",'if (src / "tests/test_redistricting.py").exists():','if False:'),
("missing draw.html not checked up front",'toy / "engine" / "engine.js", draw / "draw.html"):','toy / "engine" / "engine.js"):'),
("missing METHOD source raises",'if (src / "docs/REDISTRICTING.md").exists():','if True:'),
("two source arguments accepted",'if len(args) != 1:','if len(args) < 1:'),
]
for n,a,b in M:
    assert s.count(a)==1,(n,s.count(a))
    p.write_text(s.replace(a,b)); r=subprocess.run([sys.executable,"-m","pytest","-q","-x","-p","no:cacheprovider",*T],cwd=R,capture_output=True,text=True); p.write_text(s)
    f=[l for l in r.stdout.splitlines() if l.startswith("FAILED")]
    print("caught" if r.returncode==1 else f"MISSED(exit {r.returncode})",n,"|",(f or [""])[0][33:110],flush=True)
