/* EABI helpers and C++ runtime bits the plugins need; QNX's libc.so.3 exports none of the __aeabi_* helpers. */
typedef unsigned long long u64; typedef long long s64; typedef unsigned u32;
u64 __udivmoddi4(u64 n, u64 d, u64 *rem) {
    u64 q = 0, r = 0; int i;
    if (d == 0) { if (rem) *rem = 0; return ~0ULL; }
    for (i = 63; i >= 0; --i) { r = (r << 1) | ((n >> i) & 1); if (r >= d) { r -= d; q |= 1ULL << i; } }
    if (rem) *rem = r; return q;
}
static u32 udiv32(u32 n, u32 d, u32 *rem) {
    u32 q = 0, r = 0; int i;
    if (d == 0) { *rem = 0; return ~0u; }
    for (i = 31; i >= 0; --i) { r = (r << 1) | ((n >> i) & 1); if (r >= d) { r -= d; q |= 1u << i; } }
    *rem = r; return q;
}
u32 __aeabi_uidiv(u32 n, u32 d) { u32 r; return udiv32(n, d, &r); }
u64 __aeabi_uidivmod(u32 n, u32 d) { u32 r, q = udiv32(n, d, &r); return ((u64)r << 32) | q; }
int __aeabi_idiv(int n, int d) { u32 r; u32 q = udiv32(n < 0 ? -(u32)n : (u32)n, d < 0 ? -(u32)d : (u32)d, &r); return (n < 0) != (d < 0) ? -(int)q : (int)q; }
u64 __aeabi_idivmod(int n, int d) { u32 r; u32 q = udiv32(n < 0 ? -(u32)n : (u32)n, d < 0 ? -(u32)d : (u32)d, &r);
    int qs = (n < 0) != (d < 0) ? -(int)q : (int)q; int rs = n < 0 ? -(int)r : (int)r; return ((u64)(u32)rs << 32) | (u32)qs; }
s64 __divmoddi4(s64 n, s64 d, s64 *rem) { u64 r; int neg = (n < 0) != (d < 0);
    u64 q = __udivmoddi4(n < 0 ? -(u64)n : (u64)n, d < 0 ? -(u64)d : (u64)d, &r);
    if (rem) *rem = n < 0 ? -(s64)r : (s64)r; return neg ? -(s64)q : (s64)q; }
void *memcpy(void *, const void *, unsigned); void *memmove(void *, const void *, unsigned); void *memset(void *, int, unsigned);
void __aeabi_memcpy(void *d, const void *s, unsigned n) { memcpy(d, s, n); }
void __aeabi_memcpy4(void *d, const void *s, unsigned n) { memcpy(d, s, n); }
void __aeabi_memcpy8(void *d, const void *s, unsigned n) { memcpy(d, s, n); }
void __aeabi_memmove(void *d, const void *s, unsigned n) { memmove(d, s, n); }
void __aeabi_memmove4(void *d, const void *s, unsigned n) { memmove(d, s, n); }
void __aeabi_memmove8(void *d, const void *s, unsigned n) { memmove(d, s, n); }
void __aeabi_memset(void *d, unsigned n, int c) { memset(d, c, n); }
void __aeabi_memset4(void *d, unsigned n, int c) { memset(d, c, n); }
void __aeabi_memset8(void *d, unsigned n, int c) { memset(d, c, n); }
void __aeabi_memclr(void *d, unsigned n) { memset(d, 0, n); }
void __aeabi_memclr4(void *d, unsigned n) { memset(d, 0, n); }
void __aeabi_memclr8(void *d, unsigned n) { memset(d, 0, n); }
void abort(void);
void __cxa_pure_virtual(void) { abort(); }
__attribute__((visibility("hidden"))) void *__dso_handle = &__dso_handle;
double __aeabi_ul2d(u64 x) { return (double)(u32)(x >> 32) * 4294967296.0 + (double)(u32)x; }
double __aeabi_l2d(s64 x) { return x < 0 ? -__aeabi_ul2d(-(u64)x) : __aeabi_ul2d((u64)x); }
/* 패키지 점검(tools/gauge/check.py)이 한글판 프로그램인지 알아보는 표시 */
const char mini_idrive_deck_build[] __attribute__((used)) = "MINI_iDrive_Deck native build";
