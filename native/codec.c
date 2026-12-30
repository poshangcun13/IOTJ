#include "pack.h"
/* Test packets only. Policies 0:R 1:S 2:Rfit 3:U 4:V 5:L 6:P 7:K 8:J.
   Exogenous per-frame grant is passed only to the transmitter. */
static int offset(int phase, int t) { return (phase + 3 - t % 3) % 3; }
static int high(const int *v, int b, int m, int k) {
  return (v[k] & mask(b)) >> m;
}
API int make(const int *x, int start, int n, int b, int m, int B, int mode,
             const U *shorts, Pkt *out, int *raw) {
  if (b < 5 || b > 24 || m < 1 || m > b - 4 || B < 7 || B > 320 || start < 0 ||
      n < 1 || start > INT_MAX / 64 - n || mode < 0 || mode > 8)
    return -1;
  int h = b - m, a = (h - 2) / 2, l = h - a;
  int base = (mode == 2) ? 2 : ((mode == 1 || mode == 3 || mode == 4) ? 1 : 0);
  if (pack(x, start, n, b, m, mode >= 7 ? 320 : B, base, 3, out, raw))
    return -1;
  for (int j = 0; j < n; j++) {
    int t = start + j, i = t % 3, g = shorts[j] ? a : l;
    Pkt *p = out + j;
    const int *v = x + 64 * t;
    if (mode <= 4) {
      if (mode == 4 && i == 2 && raw[j] == B) {
        for (int r = 6 + a; r < 6 + l; r++)
          p->e[r] =
              p->e[r + 1]; /* full long before cut, need last plane from x */
        p->e[5 + l] = 0;
        for (int c = 0; c < 8; c++)
          p->e[5 + l] |= ((high(v, b, m, c) >> (l - 1)) & 1) << c;
      }
      p->ne -= l - g;
    } else if (mode <= 6) {
      for (int r = 6; r < 32; r++)
        p->e[r] = 0;
      p->ne = 6 + g;
      if (mode == 5) {
/* Optional precomputation of both grant-aware labels. */
#ifdef DUAL
        U buf[2][32] = {{0}};
        int at0 = 48, at1 = 48;
        for (int c = 0; c < 8; c++) {
          int v0 = high(v, b, m, c), low = v0 & mask(a);
          bits(buf[0], &at0, low, a);
          bits(buf[1], &at1, (v0 >> a) + 2 * i * low, l);
        }
        for (int r = 0; r < 6; r++)
          buf[0][r] = buf[1][r] = p->e[r];
        for (int r = 0; r < 6 + g; r++)
          p->e[r] = buf[!shorts[j]][r];
#else
        int at = 48;
        for (int c = 0; c < 8; c++) {
          int v0 = high(v, b, m, c), low = v0 & mask(a);
          bits(p->e, &at, shorts[j] ? low : (v0 >> a) + 2 * i * low, g);
        }
#endif
      } else {
        p->e[4] = 8;
        p->e[5] = 128 + m;
        int at = 48, w[4];
        for (int c = 0; c < 4; c++) {
          int x0 = high(v, b, m, 2 * c), y0 = high(v, b, m, 2 * c + 1);
          bits(p->e, &at, i == 0 ? x0 : (i == 1 ? y0 : x0 + y0), h);
          w[c] = i == 0 ? y0 : x0;
        }
        for (int k = 4 * h - 1; k >= 0; k--)
          bits(p->e, &at, w[k / h] >> (k % h), 1);
      }
    } else {
      int cap = mode == 7 ? B : B + 6 + g;
      p->ne = 0;
      p->nb = raw[j] + (i == 2 ? h : 0);
      if (i == 2) {
        int at = raw[j] * 8;
        for (int c = 0; c < 8; c++)
          bits(p->b, &at, high(v, b, m, c), h);
      }
      if (p->nb > cap)
        p->nb = 0;
      if (!p->nb)
        for (int z = 0; z < 320; z++)
          p->b[z] = 0;
    }
    for (int z = p->ne; z < 32; z++)
      p->e[z] = 0;
  }
  return 0;
}
static int trial(int x, int h, int a, int phase, int trim) {
  int q = label(x, h, a, phase);
  return phase == 2 && trim ? (q & mask(a)) + ((q >> (a + 1)) << a) : q;
}
/* Solve the observed labels, never the hidden grant. */
static int scalar(int h, int a, int d[3], int y[3], int width[3], int tight,
                  int trim) {
  int l = h - a, low = mask(a), M = mask(h), x = 0;
  if (width[0] && width[1]) {
    int lo = (y[0] + d[1] - d[0]) & low;
    int mid =
        width[0] == a ? (y[1] >> a) : (((y[0] + d[1] - d[0]) & mask(l)) >> a);
    x = (((y[1] & low) << l) + (mid << a) + lo - d[1]) & M;
  } else if (width[0]) {
    if (tight && !trim && width[0] == a)
      return -1;
    int lo = (y[0] + d[2] - d[0]) & low;
    int mid = width[0] == l ? (((y[0] + d[2] - d[0]) & mask(l)) >> a)
                            : (y[2] >> (a + (!trim)));
    x = ((((y[2] & low) ^ lo) << l) + (mid << a) + lo - d[2]) & M;
  } else {
    int u = y[1] & low, delta = (d[2] - d[1]) & M;
    int found = 0;
    for (int c = 0; c < 2; c++) {
      int top = (u + (delta >> l) + c) & low;
      int lo = top ^ (y[2] & low);
      int variants = (width[1] == a && tight && !trim) ? 2 : 1;
      for (int r = 0; r < variants; r++) {
        int q;
        if (width[1] == l)
          q = ((u << l) + ((y[1] >> a) << a) + ((lo - delta) & low) - d[1]) & M;
        else
          q = ((top << l) + ((y[2] >> (a + (!trim))) << a) + (r << (l - 1)) +
               lo - d[2]) &
              M;
        if ((((q + d[2]) & M) >> l) != top)
          continue;
        if ((label((q + d[1]) & M, h, a, 1) & mask(width[1])) != y[1])
          continue;
        if ((trial((q + d[2]) & M, h, a, 2, trim) & mask(width[2])) != y[2])
          continue;
        if (found && x != q)
          return -1;
        x = q;
        found = 1;
      }
    }
    if (!found)
      return -2;
  }
  for (int k = 0; k < 3; k++)
    if (width[k] &&
        (trial((x + d[k]) & M, h, a, k, trim) & mask(width[k])) != y[k])
      return -2;
  return x;
}
static int local(int h, int a, int d[3], int y[3], int width[3]) {
  int i = width[0] ? 0 : 1, j = width[0] && width[1] ? 1 : 2, l = h - a,
      low = mask(a);
  int lo;
  if (width[i] == a || width[j] == a) {
    int k = width[i] == a ? i : j;
    i = i + j - k;
    lo = (y[k] + d[i] - d[k]) & low;
  } else {
    int delta = d[j] - d[i], u = delta >> a, c = (y[j] - y[i] - u) & 1;
    int m = (y[j] - y[i] - u - c) & mask(l);
    lo = (j - i == 2 ? (m >> 2) - delta : (m >> 1) - j * delta) & low;
  }
  int x = ((((y[i] - 2 * i * lo) & mask(l)) << a) + lo - d[i]) & mask(h);
  for (int k = 0; k < 3; k++)
    if (width[k]) {
      int v = (x + d[k]) & mask(h), q = v & low;
      if ((width[k] == a ? q : ((v >> a) + 2 * k * q) & mask(l)) != y[k])
        return -2;
    }
  return x;
}
static void paired(const Pkt *p, int h, int l0, int l1, int ds[3][8],
                   int *origin) {
  int i = (p[l0].ne >= p[l1].ne) ? l0 : l1, j = l0 + l1 - i;
  int pi = seq(p[i].b) % 3, pj = seq(p[j].b) % 3;
  int r = 8 * (p[i].ne - 6), D = 4 * h, m = mask(h);
  for (int c = 0; c < 4; c++) {
    int at = 48 + c * h, u = readbits(p[i].e, &at, h), n = 2 * D - r - c * h;
    if (n < 0)
      n = 0;
    if (n > h)
      n = h;
    at = 48 + c * h;
    int w = readbits(p[j].e, &at, n);
    int dx = ds[j][2 * c] - ds[i][2 * c],
        dy = ds[j][2 * c + 1] - ds[i][2 * c + 1];
    int v = pi == 0 ? w - dy - (pj == 2 ? u + dx : 0)
                    : (pi == 1 ? w - dx - (pj == 2 ? u + dy : 0)
                               : (pj == 0 ? w - dx : u - w + dy));
    v &= mask(n);
    for (int k = n; k < h; k++) {
      at = 48 + 2 * D - 1 - c * h - k;
      v |= readbits(p[i].e, &at, 1) << k;
    }
    origin[2 * c] = ((pi == 0 ? u : v) - ds[i][2 * c]) & m;
    origin[2 * c + 1] =
        ((pi == 0 ? v : (pi == 1 ? u : u - v)) - ds[i][2 * c + 1]) & m;
  }
}
API int receive(const Pkt *p, int b, int B, int mode, int *out) {
  int count = 0, idx[3];
  for (int k = 0; k < 3; k++) {
    if (!p[k].nb)
      return 0;
    if (p[k].ne)
      idx[count++] = k;
  }
  if (mode < 7 && count < 2)
    return 0;
  int t = seq(p->b), m = p->b[5], h = b - m, a = (h - 2) / 2, ci = offset(2, t);
  int tight = (mode == 1 || mode == 3 || mode == 4) && p[ci].nb == B;
  if (mode == 1 && tight)
    return 0;
  int low[3][8], qq[3][8] = {0}, step[3][8], ds[3][8], w[3] = {0}, origin[8];
  for (int k = 0; k < 3; k++) {
    const U *buf = p[k].b;
    int at = 48;
    if (seq(buf) != t + k || buf[4] != 8 || buf[5] != m)
      return -1;
    for (int c = 0; c < 8; c++) {
      int wid = readbits(buf, &at, 5);
      out[k * 64 + c] = 0;
      for (int r = 1; r < 8; r++)
        out[k * 64 + 8 * r + c] =
            out[k * 64 + 8 * (r - 1) + c] + un(readbits(buf, &at, wid));
    }
    for (int c = 0; c < 8; c++)
      low[k][c] = readbits(buf, &at, m);
    if (readbits(buf, &at, 1))
      for (int c = 0; c < 8; c++) {
        int u = 0;
        while (!readbits(buf, &at, 1)) {
          u++;
          if (u > 24)
            return -2;
        }
        qq[k][c] = un((1 << u) + readbits(buf, &at, u) - 1);
      }
    if ((at + 7) / 8 > p[k].nb)
      return -3;
    if (p[k].ne) {
      if (seq(p[k].e) != t + k)
        return -4;
      w[(t + k) % 3] = p[k].ne - 6;
    }
    for (int c = 0; c < 8; c++) {
      int u = 0;
      if (k) {
        int v = out[(k - 1) * 64 + 56 + c];
        u = step[k - 1][c] + v + s(low[k][c] - low[k - 1][c] - v, m) +
            qq[k][c] * (1 << m);
      }
      step[k][c] = u;
      ds[k][c] = ((u + low[0][c]) >> m) & mask(h);
    }
  }
  if (mode == 6)
    paired(p, h, idx[0], idx[1], ds, origin);
  else if (mode >= 7) {
    int at = 8 * (p[ci].nb - h);
    for (int c = 0; c < 8; c++)
      origin[c] = (readbits(p[ci].b, &at, h) - ds[ci][c]) & mask(h);
  } else
    for (int c = 0; c < 8; c++) {
      int d[3], v[3] = {0};
      for (int k = 0; k < 3; k++) {
        int i = (t + k) % 3;
        d[i] = ds[k][c];
        if (mode == 5) {
          int at = 48 + c * w[i];
          v[i] = readbits(p[k].e, &at, w[i]);
        } else
          for (int r = 0; r < w[i]; r++)
            v[i] |= (((p[k].e[6 + r] >> c) & 1) << r);
      }
      int x = mode == 5 ? local(h, a, d, v, w)
                        : scalar(h, a, d, v, w, tight, tight && mode == 4);
      if (x == -1)
        return 0;
      if (x < 0)
        return -5;
      origin[c] = x;
    }
  for (int k = 0; k < 3; k++)
    for (int c = 0; c < 8; c++)
      for (int r = 0; r < 8; r++) {
        int ix = k * 64 + 8 * r + c;
        out[ix] = s(out[ix] + step[k][c] + low[0][c] + (origin[c] << m), b);
      }
  return 1;
}
/* Match every returned integer before caching a decision by received pattern.
   Use no erased length. A reason code 2 records an actual wrong answer. */
API int allcases(const Pkt *p, const int *f, int n, int b, int B, int mode,
                 U *result) {
  int out[192];
  for (int t = 0; t < n - 2; t++) {
    Pkt tmp[3] = {p[t], p[t + 1], p[t + 2]};
    for (int er = 3; er >= 0; er--) {
      int k = offset(er, t);
      if (er != 3) {
        tmp[k].ne = 0;
        for (int r = 0; r < 32; r++)
          tmp[k].e[r] = 0;
      }
      int x = receive(tmp, b, B, mode, out);
      if (x < 0)
        return x;
      if (x)
        for (int i = 0; i < 192; i++)
          if (out[i] != f[64 * t + i]) {
            x = 2;
            break;
          }
      result[4 * t + er] = x;
      if (er != 3)
        tmp[k] = p[t + k];
    }
  }
  return 0;
}
API void fifo(const int *b, const int *e, int n, double rate, double *db,
              double *de) {
  double backlog = 0;
  for (int i = 0; i < n; i++) {
    backlog = backlog > 1 ? backlog - 1 : 0;
    for (int j = 0; j < 2; j++) {
      double *d = j ? de : db;
      int len = j ? e[i] : b[i];
      if (!len) {
        d[i] = 0;
        continue;
      }
      double v = backlog + len / rate;
      if (v > 4.0)
        d[i] = 1.e10;
      else
        d[i] = backlog = v;
    }
  }
}

/* 0 exact, 1 invalid, 2 capacity, 3 lost, 4 deadline or queue drop, 5 refused,
 * 6 wrong */
API void score(int n, const U *flag, const int *b, const U *bl, const U *el,
               const double *db, const double *de, const U *dec, const U *tight,
               int mode, U *out, int *tot) {
  int streak = 0;
  for (int j = 0; j < n - 2; j++) {
    int sh = 3, er = 3, shorts = 0, miss = 0, late = 0, overflow = 0, base = 0,
        blate = 0;
    for (int k = 0; k < 3; k++) {
      int t = j + k;
      if (flag[t]) {
        sh = t % 3;
        shorts++;
      }
      overflow += !b[t];
      base += bl[t];
      blate += db[t] > 3 - k + 1e-10;
      if (mode < 7) {
        miss += el[t];
        if (el[t] || de[t] > 3 - k + 1e-10) {
          er = t % 3;
          late++;
        }
      }
    }
    int r = 0;
    if (shorts > 1)
      r = 1;
    else if (overflow || (mode == 1 && tight[j]))
      r = 2;
    else if (base || miss > 1)
      r = 3;
    else if (blate || late > 1)
      r = 4;
    else {
      int c = dec[16 * j + 4 * sh + er];
      r = c == 1 ? 0 : (c == 0 ? 5 : 6);
    }
    out[j] = r;
    tot[r]++;
    if (!r)
      tot[7] += tight[j];
    if (r)
      streak++;
    else
      streak = 0;
    if (streak > tot[8])
      tot[8] = streak;
  }
}
