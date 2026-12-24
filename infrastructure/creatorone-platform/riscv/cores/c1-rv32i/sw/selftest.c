/* Small C self-test for c1-rv32i: sort, checksum, Fibonacci and a CRC, results
   written to the signature area at 0x1000. main's return value goes to 0x1000. */
#define SIG ((volatile unsigned *)0x1000)
static unsigned crc32(const unsigned char *p, int n) {
    unsigned c = 0xFFFFFFFFu;
    for (int i = 0; i < n; i++) { c ^= p[i]; for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & -(c & 1)); }
    return ~c;
}
static unsigned mul(unsigned a, unsigned b) { unsigned r = 0; while (b) { if (b & 1) r += a; a <<= 1; b >>= 1; } return r; }
int main(void) {
    int v[16] = {9, -3, 44, 7, 0, 18, -21, 5, 13, 2, 99, -1, 6, 31, 8, 4};
    for (int i = 1; i < 16; i++) { int x = v[i], j = i - 1; while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; j--; } v[j + 1] = x; }
    unsigned s = 0; for (int i = 0; i < 16; i++) { s = mul(s, 31) + (unsigned)v[i]; SIG[4 + i] = (unsigned)v[i]; }
    unsigned a = 0, b = 1; for (int i = 0; i < 30; i++) { unsigned t = a + b; a = b; b = t; }
    const char msg[] = "CreatorOne c1-rv32i";
    SIG[1] = s; SIG[2] = a; SIG[3] = crc32((const unsigned char *)msg, sizeof msg - 1);
    return (int)(s ^ a ^ SIG[3]);
}
/* the compiler copies the arrays with memcpy; there is no C library here */
void *memcpy(void *d, const void *s, unsigned n) { unsigned char *o = d; const unsigned char *i = s; while (n--) *o++ = *i++; return d; }
