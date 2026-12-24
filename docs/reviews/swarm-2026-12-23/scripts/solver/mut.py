import subprocess,shutil,sys
S='redistricting/solver.py'; M='redistricting/metrics.py'; src={S:open(S).read(),M:open(M).read()}
muts=[(S,"if labels[uu] != a_ or not _connected_without(uu, a_, labels, indptr, indices):","if labels[uu] != a_:"),
(S,"            good &= movable[u]\n","            pass\n"),
(S,"(cd[cu, dst] <= 0).astype(float) - (cd[cu, src] <= wu).astype(float)","(cd[cu, dst] < 0).astype(float) + (cd[cu, src] <= wu).astype(float)"),
(S,"(dsq < -1e-9 * target ** 2)","(dsq < 1e-1 * target ** 2)"),
(S,"rng = np.random.default_rng([seed, trial])","rng = np.random.default_rng([0, trial])"),
(S,"if best is None or val < best[0]:","if best is None or val > best[0]:"),
(S,"oi = orphans[np.argmin(cpop[orphans])]","oi = orphans[np.argmax(cpop[orphans])]"),
(S,"labels[members] = np.bincount(nb).argmax()","labels[members] = nb.min()"),
(S,"if cpop[ci] > best[d]:","if best[d] < 0:"),
(S,"cut = int(np.searchsorted(cum, cum[-1] * k1 / kk)) + 1","cut = ids.size * k1 // kk"),
(S,"axis = np.linalg.eigh(cov)[1][:, -1]","axis = np.linalg.eigh(cov)[1][:, 0]"),
(S,"d2 = np.minimum(d2, np.sum((xy - c) ** 2, axis=1))","d2 = np.sum((xy - c) ** 2, axis=1)"),
(S,"p = np.maximum(w, 0).astype(float)","p = np.ones(len(w))"),
(S,"< min_sep ** 2:","< 0:"),
(S,"    labels = enforce_contiguity(labels, adj, w, k)\n    labels, moves","    labels, moves"),
(S,"    centers = _centroids(xy, w, labels, k, centers)\n    return PartitionResult(labels, centers, iters","    return PartitionResult(labels, centers, iters"),
(S,"v = np.zeros(k) if v is None else np.asarray(v, float).copy()","v = np.zeros(k) if v is None else np.asarray(v, float); v *= 1; v += 1"),
(S,"d = dijkstra(graph, directed=False, indices=src).T","d = dijkstra(graph, directed=False, indices=src).T; rng_ = hash('x') % 7; d = d * (1 + 0.1 * rng_ * (np.arange(d.shape[1]) % 2))"),
(S,"if k < 1 or k > n:","if k > n:"),
(M,"4 * np.pi * area","np.pi * area"),
(M,"sel = (labels == d) & (pop > 0)","sel = (labels == d)"),
(M,"float(dev.max() - dev.min())","float(2*np.abs(dev).max())"),
(M,"live = pop > 0","live = pop >= 0"),
(M,"np.sum(per_county > 1)","np.sum(per_county > 2)"),
(M,"d.pieces == 1 for","d.pieces <= 1 for"),
(M,"pp.min()","pp.max()"),
]
T=['tests/test_solver_invariants.py','tests/test_solver_assignment.py','tests/test_solver_real_states.py','tests/test_metrics_plan.py']
try:
    for f,a,b in muts:
        assert src[f].count(a)==1,(a,src[f].count(a))
        open(f,'w').write(src[f].replace(a,b))
        r=subprocess.run([sys.executable,'-m','pytest','-q','-x','--timeout=60',*(T if f==S else T[3:])],capture_output=True,text=True)
        print('KILLED ' if r.returncode else 'SURVIVED',a[:70].strip().replace('\n',' '), '|', next((l[:110] for l in r.stdout.splitlines() if l.startswith('FAILED')),''),flush=True); open(f,'w').write(src[f])
finally:
    for f in src: open(f,'w').write(src[f])
