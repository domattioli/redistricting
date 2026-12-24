/* ReCom sampler used by the pilot in docs/publication (see pilot-plan.md).

   One move: pick a random edge whose ends lie in different districts, merge those two districts, draw a random
   maximum spanning tree on the merged units (edge weights uniform on [0, w)), and cut a random tree edge that leaves
   both sides within the population tolerance. If no such edge exists after 50 trees, pick a new pair.
   This is the recipe of DeFord, Duchin and Solomon (arXiv:1911.05725), with the "random cut edge" pair choice.
   The sampler sees populations, the neighbour graph and, for one arm, county membership. Votes are only counted on
   the plans it has already produced. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct { uint64_t s[4]; } Rng;
static uint64_t splitmix(uint64_t *x) {
    uint64_t z = (*x += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static uint64_t rotl(uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
static uint64_t next64(Rng *r) { /* xoshiro256** */
    uint64_t *s = r->s, out = rotl(s[1] * 5, 7) * 9, t = s[1] << 17;
    s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]; s[2] ^= t; s[3] = rotl(s[3], 45);
    return out;
}
static double unif(Rng *r) { return (next64(r) >> 11) * (1.0 / 9007199254740992.0); }
static int below(Rng *r, int n) { return (int)(unif(r) * n); }

typedef struct {
    int n, m;
    const int32_t *eu, *ev;
    const double *w;      /* upper end of each edge's random weight */
    const double *pop;
    int *node, *local;    /* units of the current region, and their index inside it */
    int *ledge;           /* graph edges inside the region */
    uint64_t *key;        /* sort keys: weight in the high bits, edge index in the low bits */
    uint64_t *tmp;
    int *uf, *head, *nxt, *to, *order, *parent;
    double *sub;
    int *cand;
    unsigned char *side;
} Work;

static int find(int *uf, int x) { while (uf[x] != x) { uf[x] = uf[uf[x]]; x = uf[x]; } return x; }

/* Sort descending by the top 32 bits (radix, 4 passes of 8 bits). */
static void sort_desc(uint64_t *a, uint64_t *b, int n) {
    for (int pass = 0; pass < 4; pass++) {
        int shift = 32 + 8 * pass, cnt[257] = {0};
        for (int i = 0; i < n; i++) cnt[255 - ((a[i] >> shift) & 255) + 1]++;
        for (int i = 0; i < 256; i++) cnt[i + 1] += cnt[i];
        for (int i = 0; i < n; i++) b[cnt[255 - ((a[i] >> shift) & 255)]++] = a[i];
        uint64_t *t = a; a = b; b = t;
    }
}

/* Draw one spanning tree on the region (nn units, ne edges); fill order, parent, sub. Returns 0 if disconnected. */
static int draw_tree(Work *k, int nn, int ne, double wmax, int root, Rng *r) {
    for (int i = 0; i < ne; i++) {
        double w = unif(r) * k->w[k->ledge[i]] / wmax;
        k->key[i] = ((uint64_t)(w * 4294967295.0) << 32) | (uint32_t)k->ledge[i];
    }
    sort_desc(k->key, k->tmp, ne);
    for (int i = 0; i < nn; i++) { k->uf[i] = i; k->head[i] = -1; }
    int got = 0;
    for (int i = 0; i < ne && got < nn - 1; i++) {
        int e = (int)(uint32_t)k->key[i], a = k->local[k->eu[e]], b = k->local[k->ev[e]];
        int ra = find(k->uf, a), rb = find(k->uf, b);
        if (ra == rb) continue;
        k->uf[ra] = rb;
        k->to[2 * got] = b; k->nxt[2 * got] = k->head[a]; k->head[a] = 2 * got;
        k->to[2 * got + 1] = a; k->nxt[2 * got + 1] = k->head[b]; k->head[b] = 2 * got + 1;
        got++;
    }
    if (got < nn - 1) return 0;
    int top = 0;
    k->order[top++] = root; k->parent[root] = -1;
    for (int i = 0; i < top; i++) {
        int v = k->order[i];
        for (int q = k->head[v]; q >= 0; q = k->nxt[q])
            if (k->to[q] != k->parent[v]) { k->parent[k->to[q]] = v; k->order[top++] = k->to[q]; }
    }
    for (int i = 0; i < nn; i++) k->sub[i] = k->pop[k->node[i]];
    for (int i = nn - 1; i > 0; i--) k->sub[k->parent[k->order[i]]] += k->sub[k->order[i]];
    return 1;
}

static void mark_side(Work *k, int nn, int v) {
    memset(k->side, 0, nn);
    k->side[v] = 1;
    for (int i = 0; i < nn; i++) { int u = k->order[i]; if (k->parent[u] >= 0 && k->side[k->parent[u]]) k->side[u] = 1; }
}

/* Collect the units with label a or b (b may be -1) and the edges among them. */
static void region(Work *k, const int32_t *lab, int a, int b, int *nn, int *ne, double *wmax) {
    int c = 0, d = 0; double w = 0;
    for (int i = 0; i < k->n; i++) if (lab[i] == a || lab[i] == b) { k->local[i] = c; k->node[c++] = i; }
    for (int e = 0; e < k->m; e++) {
        int x = lab[k->eu[e]], y = lab[k->ev[e]];
        if ((x == a || x == b) && (y == a || y == b)) { k->ledge[d++] = e; if (k->w[e] > w) w = k->w[e]; }
    }
    *nn = c; *ne = d; *wmax = w;
}

static int start_plan(Work *k, int nd, double tol, int32_t *lab, Rng *r) {
    double total = 0; for (int i = 0; i < k->n; i++) total += k->pop[i];
    double ideal = total / nd;
    for (int attempt = 0; attempt < 500; attempt++) {
        for (int i = 0; i < k->n; i++) lab[i] = -2;
        int ok = 1;
        for (int j = 0; j < nd - 1 && ok; j++) {
            int nn, ne; double wmax; region(k, lab, -2, -2, &nn, &ne, &wmax);
            double tot = 0; for (int i = 0; i < nn; i++) tot += k->pop[k->node[i]];
            int left = nd - j - 1, placed = 0;
            for (int t = 0; t < 50 && !placed; t++) {
                if (!draw_tree(k, nn, ne, wmax, below(r, nn), r)) return 0;
                int nc = 0;
                for (int i = 1; i < nn; i++) {
                    int v = k->order[i]; double s = k->sub[v], rest = (tot - s) / left;
                    if (s >= ideal * (1 - tol) && s <= ideal * (1 + tol) && rest >= ideal * (1 - tol / 2) && rest <= ideal * (1 + tol / 2))
                        k->cand[nc++] = v;
                }
                if (nc) {
                    mark_side(k, nn, k->cand[below(r, nc)]);
                    for (int i = 0; i < nn; i++) if (k->side[i]) lab[k->node[i]] = j;
                    placed = 1;
                }
            }
            if (!placed) ok = 0;
        }
        if (ok) { for (int i = 0; i < k->n; i++) if (lab[i] == -2) lab[i] = nd - 1; return 1; }
    }
    return 0;
}

/* Run one chain. Every `keep` moves after `burn` moves, record statistics of the current plan.
   true_u, true_v: the reference (true border) graph, used only to measure plans.
   share_out: rows x nd, two-party share of party A per district, for election 0, unsorted (NULL allowed).
   seats_out: rows x nel, districts where party A leads. stat_out: rows x 4 = reference cut edges, county splits,
   districts not in one piece on the reference graph, percent of people outside their district's largest piece.
   labels_out: the last plan. Returns the number of proposals used, or -1 if no start plan was found, -2 if stuck. */
long run_chain(int n, int m, const int32_t *eu, const int32_t *ev, const double *w, const double *pop,
               int nd, double tol, long moves, long burn, long keep, uint64_t seed,
               int nel, const double *va, const double *vb, int ncty, const int32_t *cty,
               int mt, const int32_t *true_u, const int32_t *true_v,
               double *share_out, int32_t *seats_out, double *stat_out, int32_t *labels_out) {
    Work k; memset(&k, 0, sizeof k);
    k.n = n; k.m = m; k.eu = eu; k.ev = ev; k.w = w; k.pop = pop;
    k.node = malloc(n * sizeof(int)); k.local = malloc(n * sizeof(int)); k.ledge = malloc(m * sizeof(int));
    k.key = malloc(m * sizeof(uint64_t)); k.tmp = malloc(m * sizeof(uint64_t));
    k.uf = malloc(n * sizeof(int)); k.head = malloc(n * sizeof(int));
    k.nxt = malloc(2 * n * sizeof(int)); k.to = malloc(2 * n * sizeof(int));
    k.order = malloc(n * sizeof(int)); k.parent = malloc(n * sizeof(int)); k.sub = malloc(n * sizeof(double));
    k.cand = malloc(n * sizeof(int)); k.side = malloc(n);
    int *cut = malloc(m * sizeof(int)), *uf = malloc(n * sizeof(int));
    double *pp = malloc(n * sizeof(double)), *big = malloc(nd * sizeof(double));
    double *a = malloc(nd * sizeof(double)), *b = malloc(nd * sizeof(double));
    int *seen = malloc((size_t)ncty * nd * sizeof(int));
    Rng r; uint64_t sm = seed; for (int i = 0; i < 4; i++) r.s[i] = splitmix(&sm);
    double total = 0; for (int i = 0; i < n; i++) total += pop[i];
    double lo = total / nd * (1 - tol), hi = total / nd * (1 + tol);
    int32_t *lab = labels_out;
    long proposals = 0, row = 0, ret = -1;
    if (!start_plan(&k, nd, tol, lab, &r)) goto done;
    for (long mv = 1; mv <= moves; mv++) {
        for (;;) {
            if (++proposals > 100 * moves + 1000) { ret = -2; goto done; }
            int nc = 0;
            for (int e = 0; e < m; e++) if (lab[eu[e]] != lab[ev[e]]) cut[nc++] = e;
            int e = cut[below(&r, nc)], da = lab[eu[e]], db = lab[ev[e]], nn, ne; double wmax;
            region(&k, lab, da, db, &nn, &ne, &wmax);
            double tot = 0; for (int i = 0; i < nn; i++) tot += pop[k.node[i]];
            int split = 0;
            for (int t = 0; t < 50 && !split; t++) {
                if (!draw_tree(&k, nn, ne, wmax, 0, &r)) break;
                int c = 0;
                for (int i = 1; i < nn; i++) {
                    int v = k.order[i]; double s = k.sub[v];
                    if (s >= lo && s <= hi && tot - s >= lo && tot - s <= hi) k.cand[c++] = v;
                }
                if (c) { mark_side(&k, nn, k.cand[below(&r, c)]); split = 1; }
            }
            if (!split) continue;
            for (int i = 0; i < nn; i++) lab[k.node[i]] = k.side[i] ? da : db;
            break;
        }
        if (mv > burn && (mv - burn) % keep == 0) {
            for (int q = 0; q < nel; q++) {
                memset(a, 0, nd * sizeof(double)); memset(b, 0, nd * sizeof(double));
                for (int i = 0; i < n; i++) { a[lab[i]] += va[q * n + i]; b[lab[i]] += vb[q * n + i]; }
                int s = 0;
                for (int d = 0; d < nd; d++) { s += a[d] > b[d]; if (q == 0) share_out[row * nd + d] = a[d] / (a[d] + b[d]); }
                seats_out[row * nel + q] = s;
            }
            int ct = 0;
            for (int i = 0; i < n; i++) { uf[i] = i; pp[i] = 0; }
            for (int e = 0; e < mt; e++) {
                if (lab[true_u[e]] != lab[true_v[e]]) { ct++; continue; }
                int x = find(uf, true_u[e]), y = find(uf, true_v[e]); if (x != y) uf[x] = y;
            }
            memset(seen, 0, (size_t)ncty * nd * sizeof(int));
            int splits = 0;
            for (int i = 0; i < n; i++) { pp[find(uf, i)] += pop[i]; int *z = &seen[(size_t)cty[i] * nd + lab[i]]; if (!*z) { *z = 1; splits++; } }
            for (int c = 0; c < ncty; c++) { int any = 0; for (int d = 0; d < nd; d++) any |= seen[(size_t)c * nd + d]; splits -= any; }
            for (int d = 0; d < nd; d++) big[d] = -1;
            int broken = 0; double stray = total;
            memset(a, 0, nd * sizeof(double));
            for (int i = 0; i < n; i++) if (find(uf, i) == i) { int d = lab[i]; a[d]++; if (pp[i] > big[d]) big[d] = pp[i]; }
            for (int d = 0; d < nd; d++) { broken += a[d] > 1; stray -= big[d]; }
            double *o = stat_out + 4 * row;
            o[0] = ct; o[1] = splits; o[2] = broken; o[3] = 100.0 * stray / total;
            row++;
        }
    }
    ret = proposals;
done:
    free(k.node); free(k.local); free(k.ledge); free(k.key); free(k.tmp); free(k.uf); free(k.head); free(k.nxt);
    free(k.to); free(k.order); free(k.parent); free(k.sub); free(k.cand); free(k.side);
    free(cut); free(uf); free(pp); free(big); free(a); free(b); free(seen);
    return ret;
}
