/* Independent fixed-size test codec. Only accepts harness-created packets. */
typedef unsigned char U;
typedef struct {
  U b[320], e[32];
  int nb, ne;
} Pkt;
#if defined(_WIN32)
#define API __declspec(dllexport)
#else
#define API
#endif
#include <limits.h>
#if INT_MAX != 2147483647 || CHAR_BIT != 8 || (-2 >> 1) != -1
#error                                                                         \
    "The research harness requires 32-bit int, 8-bit bytes and arithmetic right shift."
#endif
static int mask(int w) { return (1 << w) - 1; }
static int s(int x, int b) {
  int m = 1 << (b - 1);
  return ((x + m) & (2 * m - 1)) - m;
}
static int zz(int x) { return x < 0 ? -2 * x - 1 : x * 2; }
static int un(int x) { return x % 2 ? -(x / 2) - 1 : x / 2; }
static int width(int v) {
  int k = 0;
  while (v) {
    v >>= 1;
    k++;
  }
  return k;
}
static void bits(U *p, int *i, int x, int n) {
  for (int k = 0; k < n; k++, (*i)++)
    if ((x >> k) & 1)
      p[*i / 8] |= 1 << (*i % 8);
}
static int readbits(const U *p, int *i, int n) {
  int v = 0;
  for (int k = 0; k < n; k++, (*i)++)
    v |= ((p[*i / 8] >> (*i % 8)) & 1) << k;
  return v;
}
static int label(int x, int h, int a, int i) {
  int l = x & mask(a), u = x >> (h - a), v = (x >> a) & mask(h - 2 * a);
  if (!i)
    return x & mask(h - a);
  if (i == 1)
    return u + (v << a);
  return (l ^ u) + ((u % 2) << a) + (v << (a + 1));
}
static int seq(const U *p) {
  return p[0] * 16777216 + p[1] * 65536 + p[2] * 256 + p[3];
}
/* Base pack adapted from the archived C byte codec. 0 R,1 S,2 Rfit. Input
 * includes preceding frame if start>0 via global x. */
API int pack(const int *x, int start, int n, int b, int m, int B, int mode,
             int sh, Pkt *out, int *raw) {
  int h = b - m, a = (h - 2) / 2;
  if (B > 320 || B < 7 || b > 24 || a < 1)
    return -1;
  for (int k = 0; k < n; k++) {
    int t = k + start, i = t % 3;
    const int *v = x + 64 * t;
    Pkt *p = out + k;
    for (int r = 0; r < 320; r++)
      p->b[r] = 0;
    for (int r = 0; r < 32; r++)
      p->e[r] = 0;
    for (int r = 0; r < 4; r++)
      p->b[r] = p->e[r] = (U)(t >> (24 - r * 8));
    p->b[4] = 8;
    p->b[5] = m;
    p->e[4] = h;
    p->e[5] = a;
    int at = 48, Q[8], use = 0;
    for (int c = 0; c < 8; c++) {
      int w = 0, d[7];
      for (int r = 0; r < 7; r++) {
        d[r] = zz(s(v[c + r * 8 + 8] - v[c + r * 8], b));
        int a0 = width(d[r]);
        if (w < a0)
          w = a0;
      }
      bits(p->b, &at, w, 5);
      for (int r = 0; r < 7; r++)
        bits(p->b, &at, d[r], w);
      Q[c] = t ? (s(v[c] - v[c - 8], b) + (1 << (m - 1))) >> m : 0;
      use |= (Q[c] != 0);
    }
    for (int c = 0; c < 8; c++) {
      bits(p->b, &at, v[c] & mask(m), m);
      int u = label((v[c] & mask(b)) >> m, h, a, i);
      for (int r = 0; r < h - a + (i == 2); r++)
        p->e[6 + r] |= ((u >> r) & 1) << c;
    }
    bits(p->b, &at, use, 1);
    if (use)
      for (int c = 0; c < 8; c++) {
        int v0 = zz(Q[c]) + 1, w = width(v0) - 1;
        bits(p->b, &at, 1 << w, w + 1);
        bits(p->b, &at, v0, w);
      }
    int need = (at + 7) / 8, ext = 6 + (sh == i ? a : h - a);
    raw[k] = need;
    if (mode == 0) {
      p->nb = need > B ? 0 : B;
      p->ne = ext + (i == 2);
    }
    if (mode == 1) {
      p->nb = need > B ? 0 : B;
      p->ne = ext;
      if (i == 2 && need != B) {
        if (p->nb)
          p->nb--;
        p->ne++;
      }
    }
    if (mode == 2) {
      int cap = B - (i == 2);
      p->nb = need <= cap ? cap : 0;
      p->ne = ext + (i == 2);
    }
    /* remove all nonreceived data */
    if (!p->nb)
      for (int r = 0; r < need; r++)
        p->b[r] = 0;
    for (int r = p->ne; r < 32; r++)
      p->e[r] = 0;
  }
  return 0;
}
