/* Compiled samename for pairs of tokenized names (oxjob #3972). Mirrors samename/near.py: greedy pairing of the parts of two
   names, then a class. Words are ids; how two different words relate comes from a table built with samename's own rules. */
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define MT 8
typedef struct { const uint64_t *key; const uint8_t *val; uint64_t mask; } Rel;               /* open addressing; key 0 = empty */
typedef struct { const int32_t *row; const int8_t *nt; const int32_t *T; const int8_t *F; const int32_t *J; const int8_t *comma; const uint64_t *glue; /* hash of the letters run together, same for any rotation */
                 const int8_t *len; const float *share; const float *freq; const uint32_t *mask, *dm; const int8_t *py; const char *chr; const int64_t *off; Rel r; } S;
enum { NONE, FULL, INI2, INI1, INI1P, SUR, TYPO, MIDDLE, EXTRA, PINYIN, SURNAME, NCL };
static inline int rel(const S *s, int32_t a, int32_t b) {
    if (a > b) { int32_t t = a; a = b; b = t; }
    uint64_t k = ((uint64_t)(uint32_t)a << 32) | (uint32_t)b, h = k * 0x9E3779B97F4A7C15ull; h ^= h >> 32;
    for (uint64_t i = h & s->r.mask;; i = (i + 1) & s->r.mask) { if (!s->r.key[i]) return 0; if (s->r.key[i] == k + 1) return s->r.val[i]; }
}
static int edits(const char *x, int n, const char *y, int m, int top) {                        /* Damerau-Levenshtein, capped */
    if (abs(n - m) > top) return top + 1;
    int A[3][34], *p2 = A[0], *p = A[1], *c = A[2]; if (n > 32) n = 32; if (m > 32) m = 32;
    for (int j = 0; j <= m; j++) p[j] = j;
    for (int i = 1; i <= n; i++) { int lo = c[0] = i;
        for (int j = 1; j <= m; j++) { int v = p[j] + 1, u = c[j-1] + 1, w = p[j-1] + (x[i-1] != y[j-1]); if (u < v) v = u; if (w < v) v = w;
            if (i > 1 && j > 1 && x[i-1] == y[j-2] && x[i-2] == y[j-1] && p2[j-2] + 1 < v) v = p2[j-2] + 1; c[j] = v; if (v < lo) lo = v; }
        if (lo > top) return top + 1; int *t = p2; p2 = p; p = c; c = t; }
    return p[m];
}
static inline int skip(char c) { return c=='a'||c=='e'||c=='i'||c=='o'||c=='u'||c=='y'||c=='h'||c=='w'; }
static int closew(const S *s, int32_t a, int32_t b) {
    int n = s->len[a], m = s->len[b], k = n < m ? n : m; if (k < 3) return 0; const char *x = s->chr + s->off[a], *y = s->chr + s->off[b];
    if (!memcmp(x, y, k)) return 1;
    if (edits(x, n, y, m, k < 6 ? 1 : 2) <= (k < 6 ? 1 : 2)) return 1;
    if (k >= 4 && x[0] == y[0]) { int i = 0, j = 0, c = 0; for (;;) { while (i < n && skip(x[i])) i++; while (j < m && skip(y[j])) j++; if (i == n || j == m) return i == n && j == m && c >= 2; if (x[i++] != y[j++]) return 0; c++; } }
    return 0;
}
/* out: cls, same, close, initials, left a, left b, first parts agree (0/1), log10 frequency of the rarest agreeing given word x 10 */
static void one_row(const S *s, int32_t a, int32_t b, uint8_t *o) {
    memset(o, 0, 8); int na = s->nt[a], nb = s->nt[b]; const int32_t *A = s->T + (int64_t)a * MT, *B = s->T + (int64_t)b * MT, *JA = s->J + (int64_t)a * MT, *JB = s->J + (int64_t)b * MT; const int8_t *FA = s->F + (int64_t)a * MT, *FB = s->F + (int64_t)b * MT;
    if (!na || !nb) return; int ca = s->comma[a], cb = s->comma[b];
    int key[2 * MT * MT + 2 * MT * MT], nc = 0, any = 0;                                         /* rank<<20 | off<<16 | i<<8 | j<<4 | kind ; joins use kind 4 (a joined) / 5 */
    for (int i = 0; i < na; i++) for (int j = 0; j < nb; j++) { int off = abs(i - j), x = A[i], y = B[j];
        if (FA[i] != 1 && FB[j] != 1) { int r = x == y ? 1 : rel(s, x, y); if (r == 3) r = (ca ? i == 0 || ca == 2 && i == na - 1 : i == na - 1) || (cb ? j == 0 || cb == 2 && j == nb - 1 : j == nb - 1) ? 1 : 2; if (r) { key[nc++] = (x == y ? 0 : r == 2 ? 3 : 1) << 20 | off << 16 | i << 8 | j << 4 | (r == 2); any |= s->len[x] > 1 && (!FA[i] || !FB[j]); } }
        else if (FA[i] == 1 && FB[j] == 1) { if (s->dm[x] & s->dm[y] && (x == y || s->len[x] > 1 || s->len[y] > 1)) key[nc++] = 2 << 20 | off << 16 | i << 8 | j << 4 | 2; }
        else if (FA[i] == 1 ? s->dm[x] & s->mask[y] : s->dm[y] & s->mask[x]) key[nc++] = (s->chr[s->off[x]] != s->chr[s->off[y]] ? 5 : off ? 4 : 2) << 20 | off << 16 | i << 8 | j << 4 | 3; }
    for (int i = 0; i + 1 < na; i++) if (JA[i] >= 0) for (int j = 0; j < nb; j++) if (FB[j] != 1 && (JA[i] == B[j] || rel(s, JA[i], B[j]) == 1)) { key[nc++] = 1 << 20 | i << 8 | j << 4 | 4; any = 1; }
    for (int j = 0; j + 1 < nb; j++) if (JB[j] >= 0) for (int i = 0; i < na; i++) if (FA[i] != 1 && (JB[j] == A[i] || rel(s, JB[j], A[i]) == 1)) { key[nc++] = 1 << 20 | i << 8 | j << 4 | 5; any = 1; }
    int glued = s->glue[a] == s->glue[b] && na > 1 && nb > 1;
    if (!any && !glued) { /* the surname itself may be a slip: only when a full word is close at the surname place */
        return; }
    for (int i = 0; i < na; i++) for (int j = 0; j < nb; j++) if (!FA[i] && !FB[j] && A[i] != B[j] && !rel(s, A[i], B[j]) && s->chr[s->off[A[i]]] != '?' && s->chr[s->off[B[j]]] != '?' && closew(s, A[i], B[j])) key[nc++] = 3 << 20 | abs(i - j) << 16 | i << 8 | j << 4 | 1;
    for (int i = 1; i < nc; i++) { int k = key[i], j = i - 1; while (j >= 0 && key[j] > k) { key[j+1] = key[j]; j--; } key[j+1] = k; }
    int8_t MA[MT], MB[MT], KA[MT]; memset(MA, -1, MT); memset(MB, -1, MT); memset(KA, -1, MT);  /* partner, kind */
    int ns = 0, ncl = 0, ni = 0, npc = 0;
    for (int q = 0; q < nc; q++) { int i = key[q] >> 8 & 15, j = key[q] >> 4 & 15, k = key[q] & 15;
        if (MA[i] >= 0 || MB[j] >= 0) continue;
        if (k == 4) { if (MA[i+1] >= 0) continue; MA[i+1] = j; KA[i+1] = 0; } if (k == 5) { if (MB[j+1] >= 0) continue; MB[j+1] = i; }
        MA[i] = j; MB[j] = i; KA[i] = k == 4 || k == 5 ? 0 : k; if (k == 0 || k > 3) ns += k > 3 ? 1 : s->len[A[i]] > 1 && FA[i] != 2; else if (k == 1) { ncl++; npc += s->py[A[i]] && s->py[B[j]]; } else ni++; }
    int la = 0, lb = 0, lia = 0, lib = 0;
    for (int i = 0; i < na; i++) if (MA[i] < 0 && FA[i] != 2) { la++; lia += FA[i]; } for (int j = 0; j < nb; j++) if (MB[j] < 0 && FB[j] != 2) { lb++; lib += FB[j]; }
    /* anchor: a same pair that can be the surname. Prefer the last word (first before a comma) on both sides, then either, then a strong surname */
    int best = -1, br = 0; float fr = 9;
    for (int i = 0; i < na; i++) if (MA[i] >= 0 && KA[i] == 0 && FA[i] != 2 && s->len[A[i]] > 1) { int j = MA[i], ea = ca == 2 ? i == 0 || i == na - 1 : ca ? i == 0 : i == na - 1, eb = cb == 2 ? j == 0 || j == nb - 1 : cb ? j == 0 : j == nb - 1, sh = s->share[A[i]] >= .5f || s->share[A[i]] < 0, r = ea && eb ? 5 : (ea || eb) ? 3 + sh : sh ? 2 : 1; if (r > br) { br = r; best = i; } }
    int cls = NONE, fok = 0;
    if (best >= 0) { int bj = MA[best], fa = -1, fb = -1;
        for (int i = 0; i < na; i++) if (i != best && MA[i] != bj && FA[i] != 2) { fa = i; break; } for (int j = 0; j < nb; j++) if (j != bj && MB[j] != best && FB[j] != 2) { fb = j; break; }
        for (int i = 0; i < na; i++) if (i != best && MA[i] >= 0 && KA[i] == 0 && s->len[A[i]] > 1 && s->freq[A[i]] >= 0) { float f = __builtin_log10f(s->freq[A[i]] + 1); if (f < fr) fr = f; }
        fok = fa >= 0 && fb >= 0 && (MA[fa] == fb || (MA[fa] >= 0 && KA[fa] == 0) || (MB[fb] >= 0 && KA[MB[fb]] == 0));
        if (fa < 0 || fb < 0) cls = SUR;
        else if (br >= 2) {
            if (!la || !lb) { if (ncl) cls = npc == ncl ? PINYIN : TYPO; else if (!fok) cls = ni || ns > 1 ? MIDDLE : NONE; else cls = ns >= 2 ? FULL : ni >= 2 ? INI2 : (!la && !lb && FA[fa] == 1 && FB[fb] == 1) ? INI1 : INI1P; }
            else if (fok && MA[fa] == fb && (lia || lib)) cls = ncl && KA[fa] == 1 ? (npc == ncl ? PINYIN : TYPO) : MIDDLE;
            else if (ns >= 2) cls = EXTRA; }
        /* the surname replaced or slipped: the agreeing word is a given name, words are left (or only close) on both sides */
        if ((cls == NONE || cls == EXTRA) && br <= 3) { int g = 0; for (int i = 0; i < na; i++) if (MA[i] >= 0 && KA[i] == 0 && !FA[i] && s->len[A[i]] > 1) g++; if (g >= 2 || s->freq[A[best]] < 1e5f) { if (cls == NONE && MA[0] == 0) cls = SURNAME; } } }
    if (glued && cls != FULL) cls = (cls == NONE || cls > SUR) ? TYPO : cls;
    o[0] = cls; o[1] = ns; o[2] = ncl; o[3] = ni; o[4] = la; o[5] = lb; o[6] = fok; o[7] = fr > 8 ? 255 : (uint8_t)(fr * 10);
}
/* every reading of a against every reading of b, in both orders (greedy pairing depends on the order): the strongest class wins */
static void one(const S *s, int32_t a, int32_t b, uint8_t *o) {
    uint8_t t[8]; memset(o, 0, 8); if (a == b && s->row[a] == s->row[a+1]) { o[0] = FULL; o[1] = 2; return; }       /* a script no rule reads: the same string only */
    for (int32_t x = s->row[a]; x < s->row[a+1]; x++) for (int32_t y = s->row[b]; y < s->row[b+1]; y++) {
        one_row(s, x, y, t); if (t[0] && (!o[0] || t[0] < o[0])) memcpy(o, t, 8); if (o[0] == FULL) return;
        if (!o[0] || o[0] > SUR) { one_row(s, y, x, t); if (t[0] && (!o[0] || t[0] < o[0])) { memcpy(o, t, 8); o[4] = t[5]; o[5] = t[4]; } if (o[0] == FULL) return; } }
}
void pairs(const S *s, const int32_t *a, const int32_t *b, int64_t n, uint8_t *o, int threads) {
#pragma omp parallel for num_threads(threads) schedule(dynamic, 4096)
    for (int64_t i = 0; i < n; i++) one(s, a[i], b[i], o + 8 * i);
}
