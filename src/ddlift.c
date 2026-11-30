// ddlift.c: simulated annealing over lifts for the degree-diameter problem.
//
// A lift here is a graph on r*g vertices (i, x), i < r, x in a group G of order g, on which G acts freely by
// left multiplication. Every vertex of orbit i has d "slots". A slot is paired with another slot (of any orbit,
// its own included) and the pair carries a group element v: (i, x) ~ (j, x*v) for all x. A slot paired with
// itself carries an involution (a perfect matching inside the orbit) or the identity (the slot is unused).
// So every vertex has degree at most d by construction, and the graph's eccentricities are those of the r
// vertices (i, identity). The cost is the number of pairs (representative, vertex) further apart than k.
//
// usage: ddlift GROUPFILE r d k seconds seed OUT [steps_per_run] [T0] [T1]
//   GROUPFILE: g, then g*g integers, row a column b = a*b; element 0 is the identity.
//   On success writes OUT (line u: the neighbours of u) and OUT.meta, prints FOUND and exits 0.
//   Otherwise prints the best cost reached and exits 1.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <stdint.h>

#define MAXG 1024
#define MAXN 2048
#define MAXS 4096

static int g, r, d, k, n, S;
static uint16_t *rm;                 // rm[v*g + x] = x*v
static int inv[MAXG], invol[MAXG], ninvol;
static int partner[MAXS], volt[MAXS], tgt[MAXS];
static int bpartner[MAXS], bvolt[MAXS], ipartner[MAXS], ivolt[MAXS], have_init = 0;
static int orb[MAXN], el[MAXN];
static uint32_t stamp[MAXN], cur;
static int queue[MAXN];
static uint64_t rs;

static inline uint64_t rng(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static inline int rnd(int m) { return (int)((rng() >> 11) % (uint64_t)m); }
static inline double rnd01(void) { return (double)(rng() >> 11) / 9007199254740992.0; }

static inline void derive(int s) {
    if (partner[s] == s) tgt[s] = (volt[s] == 0) ? -1 : (s / d) * g;
    else tgt[s] = (partner[s] / d) * g;
}

static int eval(void) {
    int total = 0;
    for (int i = 0; i < r; i++) {
        cur++;
        int head = 0, tail = 0, src = i * g;
        stamp[src] = cur; queue[tail++] = src;
        for (int depth = 0; depth < k && head < tail; depth++) {
            int end = tail;
            for (; head < end; head++) {
                int u = queue[head], o = orb[u], x = el[u];
                int s = o * d;
                for (int a = 0; a < d; a++, s++) {
                    int t = tgt[s];
                    if (t < 0) continue;
                    int v = t + rm[volt[s] * g + x];
                    if (stamp[v] != cur) { stamp[v] = cur; queue[tail++] = v; }
                }
            }
        }
        total += n - tail;
    }
    return total;
}

static void random_state(void) {
    static int perm[MAXS];
    for (int s = 0; s < S; s++) perm[s] = s;
    for (int s = S - 1; s > 0; s--) { int j = rnd(s + 1); int t = perm[s]; perm[s] = perm[j]; perm[j] = t; }
    int s = 0;
    for (; s + 1 < S; s += 2) {
        int a = perm[s], b = perm[s + 1], v = rnd(g);
        partner[a] = b; partner[b] = a; volt[a] = v; volt[b] = inv[v];
    }
    if (s < S) { int a = perm[s]; partner[a] = a; volt[a] = ninvol ? invol[rnd(ninvol)] : 0; }
    for (int t = 0; t < S; t++) derive(t);
}

// undo log
static int ulog_s[8], ulog_p[8], ulog_v[8], ulog_n;
static inline void touch(int s) { ulog_s[ulog_n] = s; ulog_p[ulog_n] = partner[s]; ulog_v[ulog_n] = volt[s]; ulog_n++; }
static void undo(void) {
    for (int i = ulog_n - 1; i >= 0; i--) { partner[ulog_s[i]] = ulog_p[i]; volt[ulog_s[i]] = ulog_v[i]; }
    for (int i = 0; i < ulog_n; i++) derive(ulog_s[i]);
}
static inline void setself(int a) { partner[a] = a; volt[a] = (ninvol && rnd(8)) ? invol[rnd(ninvol)] : 0; }
static inline void link2(int a, int b) { int v = rnd(g); partner[a] = b; partner[b] = a; volt[a] = v; volt[b] = inv[v]; }

static void move(double pshape) {
    ulog_n = 0;
    double u = rnd01();
    if (u >= pshape) {                       // change one voltage
        int a = rnd(S), b = partner[a];
        touch(a);
        if (b == a) { volt[a] = (ninvol && rnd(8)) ? invol[rnd(ninvol)] : 0; }
        else { touch(b); int v = rnd(g); volt[a] = v; volt[b] = inv[v]; }
    } else if (u < pshape * 0.1 && ninvol) { // split a pair into two matchings inside their orbits
        int a = rnd(S), b = partner[a];
        if (b == a) return;
        touch(a); touch(b); setself(a); setself(b);
    } else {                                 // pair a with b; their old partners are paired with each other
        int a = rnd(S), b = rnd(S);
        if (a == b || partner[a] == b) return;
        int pa = partner[a], pb = partner[b];
        touch(a); touch(b);
        if (pa != a) touch(pa);
        if (pb != b) touch(pb);
        link2(a, b);
        if (pa != a && pb != b) link2(pa, pb);
        else if (pa != a) setself(pa);
        else if (pb != b) setself(pb);
    }
    for (int i = 0; i < ulog_n; i++) derive(ulog_s[i]);
}

static int write_graph(const char *out, const char *groupfile, long seed) {
    // the whole graph, checked from every vertex, before anything is written
    static int adj[MAXN][64]; static int deg[MAXN];
    for (int u = 0; u < n; u++) {
        deg[u] = 0; int o = orb[u], x = el[u];
        for (int a = 0; a < d; a++) {
            int s = o * d + a; if (tgt[s] < 0) continue;
            int v = tgt[s] + rm[volt[s] * g + x];
            if (v == u) continue;
            int dup = 0; for (int e = 0; e < deg[u]; e++) if (adj[u][e] == v) dup = 1;
            if (!dup) adj[u][deg[u]++] = v;
        }
    }
    for (int u = 0; u < n; u++) {
        if (deg[u] > d) return 0;
        for (int e = 0; e < deg[u]; e++) { int v = adj[u][e], back = 0; for (int f = 0; f < deg[v]; f++) if (adj[v][f] == u) back = 1; if (!back) return 0; }
        cur++; int head = 0, tail = 0; stamp[u] = cur; queue[tail++] = u;
        for (int depth = 0; depth < k && head < tail; depth++) {
            int end = tail;
            for (; head < end; head++) { int w = queue[head]; for (int e = 0; e < deg[w]; e++) { int v = adj[w][e]; if (stamp[v] != cur) { stamp[v] = cur; queue[tail++] = v; } } }
        }
        if (tail != n) return 0;
    }
    FILE *f = fopen(out, "w"); if (!f) return 0;
    for (int u = 0; u < n; u++) { for (int e = 0; e < deg[u]; e++) fprintf(f, e ? " %d" : "%d", adj[u][e]); fprintf(f, "\n"); }
    fclose(f);
    char meta[1024]; snprintf(meta, sizeof meta, "%s.meta", out);
    f = fopen(meta, "w");
    if (f) {
        fprintf(f, "group %s\nr %d\ng %d\nd %d\nk %d\nn %d\nseed %ld\nslots (slot: orbit, partner, voltage)\n", groupfile, r, g, d, k, n, seed);
        for (int s = 0; s < S; s++) fprintf(f, "%d: %d %d %d\n", s, s / d, partner[s], volt[s]);
        fclose(f);
    }
    return 1;
}

int main(int argc, char **argv) {
    if (argc < 8) { fprintf(stderr, "usage: ddlift GROUPFILE r d k seconds seed OUT [steps] [T0] [T1] [pshape]\n"); return 2; }
    const char *groupfile = argv[1];
    r = atoi(argv[2]); d = atoi(argv[3]); k = atoi(argv[4]);
    double seconds = atof(argv[5]); long seed = atol(argv[6]); const char *out = argv[7];
    long steps = argc > 8 ? atol(argv[8]) : 200000;
    FILE *f = fopen(groupfile, "r"); if (!f) { fprintf(stderr, "no group file\n"); return 2; }
    if (fscanf(f, "%d", &g) != 1 || g < 1 || g > MAXG) { fprintf(stderr, "bad group order\n"); return 2; }
    n = r * g; S = r * d;
    if (n > MAXN || S > MAXS || d > 64) { fprintf(stderr, "too large\n"); return 2; }
    double T0 = argc > 9 ? atof(argv[9]) : 0.5 * r, T1 = argc > 10 ? atof(argv[10]) : 0.05 * r;
    double pshape = argc > 11 ? atof(argv[11]) : 0.15;
    rm = malloc((size_t)g * g * sizeof(uint16_t));
    int *mul = malloc((size_t)g * g * sizeof(int));
    for (int a = 0; a < g; a++) for (int b = 0; b < g; b++) if (fscanf(f, "%d", &mul[a * g + b]) != 1) { fprintf(stderr, "short table\n"); return 2; }
    fclose(f);
    for (int a = 0; a < g; a++) if (mul[a] != a || mul[a * g] != a) { fprintf(stderr, "element 0 is not the identity\n"); return 2; }
    for (int a = 0; a < g; a++) { inv[a] = -1; for (int b = 0; b < g; b++) if (mul[a * g + b] == 0) inv[a] = b; if (inv[a] < 0) { fprintf(stderr, "no inverse\n"); return 2; } }
    ninvol = 0; for (int a = 1; a < g; a++) if (inv[a] == a) invol[ninvol++] = a;
    for (int v = 0; v < g; v++) for (int x = 0; x < g; x++) rm[v * g + x] = (uint16_t)mul[x * g + v];
    free(mul);
    for (int u = 0; u < n; u++) { orb[u] = u / g; el[u] = u % g; }
    rs = 0x9E3779B97F4A7C15ULL ^ ((uint64_t)seed * 0xD1B54A32D192ED03ULL); for (int i = 0; i < 20; i++) rng();
    struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
    long evals = 0, runs = 0; int gbest = 1 << 30;
    // DD_INIT names a file of lines "slot partner voltage": every run then starts from that state.
    if (getenv("DD_INIT")) {
        FILE *fi = fopen(getenv("DD_INIT"), "r"); if (!fi) { fprintf(stderr, "no init file\n"); return 2; }
        int a, b, v, cnt = 0;
        while (fscanf(fi, "%d %d %d", &a, &b, &v) == 3) { if (a < 0 || a >= S || b < 0 || b >= S || v < 0 || v >= g) { fprintf(stderr, "bad init line\n"); return 2; } ipartner[a] = b; ivolt[a] = v; cnt++; }
        fclose(fi);
        if (cnt != S) { fprintf(stderr, "init has %d slots, wanted %d\n", cnt, S); return 2; }
        for (int a2 = 0; a2 < S; a2++) {
            int b2 = ipartner[a2];
            if (ipartner[b2] != a2 || (b2 != a2 && ivolt[b2] != inv[ivolt[a2]]) || (b2 == a2 && inv[ivolt[a2]] != ivolt[a2])) { fprintf(stderr, "init is not a matching with inverse voltages at slot %d\n", a2); return 2; }
        }
        have_init = 1;
    }
    for (;;) {
        if (have_init) { memcpy(partner, ipartner, sizeof(int) * S); memcpy(volt, ivolt, sizeof(int) * S); for (int t = 0; t < S; t++) derive(t); }
        else random_state();
        int cost = eval(), best = cost; evals++;
        if (runs == 0 && have_init) printf("INIT cost=%d\n", cost);
        if (cost < gbest) { gbest = cost; memcpy(bpartner, partner, sizeof(int) * S); memcpy(bvolt, volt, sizeof(int) * S); }
        if (cost == 0 && write_graph(out, groupfile, seed)) { printf("FOUND n=%d d=%d k=%d r=%d g=%d group=%s runs=%ld evals=%ld seconds=0 out=%s\n", n, d, k, r, g, groupfile, runs, evals, out); return 0; }
        double T = T0, ratio = pow(T1 / T0, 1024.0 / (double)steps);
        for (long step = 0; step < steps; step++) {
            if ((step & 1023) == 1023) {
                T *= ratio;
                clock_gettime(CLOCK_MONOTONIC, &t1);
                if ((t1.tv_sec - t0.tv_sec) + 1e-9 * (t1.tv_nsec - t0.tv_nsec) > seconds) goto done;
            }
            move(pshape);
            if (ulog_n == 0) continue;
            int c2 = eval(); evals++;
            if (c2 <= cost || rnd01() < exp((cost - c2) / T)) {
                cost = c2;
                if (cost < best) best = cost;
                if (cost < gbest) { gbest = cost; memcpy(bpartner, partner, sizeof(int) * S); memcpy(bvolt, volt, sizeof(int) * S); }
                if (cost == 0) {
                    if (write_graph(out, groupfile, seed)) {
                        clock_gettime(CLOCK_MONOTONIC, &t1);
                        printf("FOUND n=%d d=%d k=%d r=%d g=%d group=%s runs=%ld evals=%ld seconds=%.0f out=%s\n", n, d, k, r, g, groupfile, runs, evals,
                               (t1.tv_sec - t0.tv_sec) + 1e-9 * (t1.tv_nsec - t0.tv_nsec), out);
                        return 0;
                    }
                    fprintf(stderr, "cost 0 but the full check failed: a bug\n"); return 3;
                }
            } else undo();
        }
        runs++;
    }
done:
    if (gbest == (1 << 30)) gbest = -1;
    if (getenv("DD_DUMPBEST") && gbest >= 0) {
        char bf[1024]; snprintf(bf, sizeof bf, "%s.best", out);
        FILE *fb = fopen(bf, "w");
        if (fb) { for (int a = 0; a < S; a++) fprintf(fb, "%d %d %d\n", a, bpartner[a], bvolt[a]); fclose(fb); }
    }
    printf("NONE n=%d d=%d k=%d r=%d g=%d group=%s runs=%ld evals=%ld best=%d\n", n, d, k, r, g, groupfile, runs, evals, gbest);
    return 1;
}
