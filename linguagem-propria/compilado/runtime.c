/* runtime.c - ver runtime.h. Sem dependencias alem de libc e OpenSSL
 * (sha256). Compila igual em glibc e musl. */
#include "runtime.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <math.h>
#include <time.h>
#include <ctype.h>
#include <sys/stat.h>
#include <unistd.h>
#include <limits.h>
#include <openssl/sha.h>

int linha_atual = 0;
TryFrame *try_topo = NULL;
char *erro_msg = NULL;

static void *xmalloc(size_t n) { void *p = malloc(n ? n : 1); if (!p) { fprintf(stderr, "sem memoria\n"); exit(1); } return p; }
static void *xrealloc(void *p, size_t n) { void *q = realloc(p, n ? n : 1); if (!q) { fprintf(stderr, "sem memoria\n"); exit(1); } return q; }
static char *xstrdup_n(const char *s, size_t n) { char *p = xmalloc(n + 1); memcpy(p, s, n); p[n] = 0; return p; }
static char *xstrdup(const char *s) { return xstrdup_n(s, strlen(s)); }

/* ================= bigint (base 1e9, sinal separado) ================= */
typedef struct {
    uint32_t *m;      /* membros, menos significativo primeiro */
    int n, cap;
    int sinal;        /* -1, 0 (zero), +1 */
} Big;

static Big *big_novo(void) { Big *b = xmalloc(sizeof(Big)); b->m = NULL; b->n = b->cap = 0; b->sinal = 0; return b; }
static void big_liberar(Big *b) { if (b) { free(b->m); free(b); } }
static void big_reserva(Big *b, int cap) { if (cap > b->cap) { b->cap = cap < 8 ? 8 : cap; b->m = xrealloc(b->m, sizeof(uint32_t) * b->cap); } }
static void big_aparar(Big *b) { while (b->n > 0 && b->m[b->n - 1] == 0) b->n--; if (b->n == 0) b->sinal = 0; }
static Big *big_copia(const Big *a) { Big *b = big_novo(); big_reserva(b, a->n); memcpy(b->m, a->m, sizeof(uint32_t) * a->n); b->n = a->n; b->sinal = a->sinal; return b; }

static Big *big_de_i64(int64_t v) {
    Big *b = big_novo();
    uint64_t u = v < 0 ? (uint64_t)(-(v + 1)) + 1 : (uint64_t)v;
    b->sinal = v == 0 ? 0 : (v < 0 ? -1 : 1);
    while (u) { big_reserva(b, b->n + 1); b->m[b->n++] = (uint32_t)(u % 1000000000u); u /= 1000000000u; }
    return b;
}
static Big *big_de_texto_dec(const char *s) {
    int neg = 0;
    if (*s == '-') { neg = 1; s++; } else if (*s == '+') s++;
    while (*s == '0') s++;
    Big *b = big_novo();
    if (!*s) return b;
    int len = (int)strlen(s);
    for (int fim = len; fim > 0; fim -= 9) {
        int ini = fim - 9 < 0 ? 0 : fim - 9;
        uint32_t parte = 0;
        for (int i = ini; i < fim; i++) parte = parte * 10 + (uint32_t)(s[i] - '0');
        big_reserva(b, b->n + 1); b->m[b->n++] = parte;
    }
    b->sinal = neg ? -1 : 1;
    big_aparar(b);
    return b;
}
static char *big_para_texto(const Big *b) {
    if (b->sinal == 0) return xstrdup("0");
    /* cada membro vira ate 9 digitos */
    size_t cap = (size_t)b->n * 9 + 2;
    char *s = xmalloc(cap), *p = s;
    if (b->sinal < 0) *p++ = '-';
    p += sprintf(p, "%u", b->m[b->n - 1]);
    for (int i = b->n - 2; i >= 0; i--) p += sprintf(p, "%09u", b->m[i]);
    return s;
}
static double big_para_double(const Big *b) {
    double d = 0;
    for (int i = b->n - 1; i >= 0; i--) d = d * 1e9 + b->m[i];
    return b->sinal < 0 ? -d : d;
}
static int big_cmp_abs(const Big *a, const Big *b) {
    if (a->n != b->n) return a->n < b->n ? -1 : 1;
    for (int i = a->n - 1; i >= 0; i--) if (a->m[i] != b->m[i]) return a->m[i] < b->m[i] ? -1 : 1;
    return 0;
}
static int big_cmp(const Big *a, const Big *b) {
    if (a->sinal != b->sinal) return a->sinal < b->sinal ? -1 : 1;
    if (a->sinal == 0) return 0;
    int c = big_cmp_abs(a, b);
    return a->sinal > 0 ? c : -c;
}
static Big *big_soma_abs(const Big *a, const Big *b, int sinal) {
    Big *r = big_novo(); big_reserva(r, (a->n > b->n ? a->n : b->n) + 1);
    uint64_t carry = 0;
    int n = a->n > b->n ? a->n : b->n;
    for (int i = 0; i < n; i++) {
        uint64_t s = carry + (i < a->n ? a->m[i] : 0) + (i < b->n ? b->m[i] : 0);
        r->m[r->n++] = (uint32_t)(s % 1000000000u); carry = s / 1000000000u;
    }
    if (carry) r->m[r->n++] = (uint32_t)carry;
    r->sinal = sinal; big_aparar(r); return r;
}
static Big *big_sub_abs(const Big *a, const Big *b, int sinal) { /* |a| >= |b| */
    Big *r = big_novo(); big_reserva(r, a->n);
    int64_t borrow = 0;
    for (int i = 0; i < a->n; i++) {
        int64_t d = (int64_t)a->m[i] - (i < b->n ? (int64_t)b->m[i] : 0) - borrow;
        if (d < 0) { d += 1000000000; borrow = 1; } else borrow = 0;
        r->m[r->n++] = (uint32_t)d;
    }
    r->sinal = sinal; big_aparar(r); return r;
}
static Big *big_soma(const Big *a, const Big *b) {
    if (a->sinal == 0) return big_copia(b);
    if (b->sinal == 0) return big_copia(a);
    if (a->sinal == b->sinal) return big_soma_abs(a, b, a->sinal);
    int c = big_cmp_abs(a, b);
    if (c == 0) return big_novo();
    if (c > 0) return big_sub_abs(a, b, a->sinal);
    return big_sub_abs(b, a, b->sinal);
}
static Big *big_sub(const Big *a, const Big *b) { Big *nb = big_copia(b); nb->sinal = -nb->sinal; Big *r = big_soma(a, nb); big_liberar(nb); return r; }
static Big *big_mul(const Big *a, const Big *b) {
    if (a->sinal == 0 || b->sinal == 0) return big_novo();
    Big *r = big_novo(); big_reserva(r, a->n + b->n);
    for (int i = 0; i < a->n + b->n; i++) r->m[i] = 0;
    r->n = a->n + b->n;
    for (int i = 0; i < a->n; i++) {
        uint64_t carry = 0;
        for (int j = 0; j < b->n; j++) {
            uint64_t cur = r->m[i + j] + (uint64_t)a->m[i] * b->m[j] + carry;
            r->m[i + j] = (uint32_t)(cur % 1000000000u); carry = cur / 1000000000u;
        }
        r->m[i + b->n] = (uint32_t)carry;
    }
    r->sinal = a->sinal * b->sinal; big_aparar(r); return r;
}
static Big *big_mul_pequeno(const Big *a, uint32_t k) {
    if (k == 0 || a->sinal == 0) return big_novo();
    Big *r = big_novo(); big_reserva(r, a->n + 1);
    uint64_t carry = 0;
    for (int i = 0; i < a->n; i++) { uint64_t cur = (uint64_t)a->m[i] * k + carry; r->m[r->n++] = (uint32_t)(cur % 1000000000u); carry = cur / 1000000000u; }
    if (carry) r->m[r->n++] = (uint32_t)carry;
    r->sinal = a->sinal; return r;
}
/* divisao longa (quociente e resto, sinais de truncamento - como o C) */
static void big_divmod(const Big *a, const Big *b, Big **q_out, Big **r_out) {
    Big *aa = big_copia(a), *bb = big_copia(b);
    aa->sinal = aa->sinal ? 1 : 0; bb->sinal = bb->sinal ? 1 : 0;
    Big *q = big_novo(), *r = big_novo();
    if (big_cmp_abs(aa, bb) >= 0) {
        big_reserva(q, aa->n); q->n = aa->n;
        for (int i = 0; i < q->n; i++) q->m[i] = 0;
        r = big_copia(aa); r->sinal = r->n ? 1 : 0;
        int desloc = aa->n - bb->n;
        for (int d = desloc; d >= 0; d--) {
            /* maior k em [0, 1e9) com bb*k*1e9^d <= r */
            uint32_t lo = 0, hi = 999999999u;
            while (lo < hi) {
                uint32_t mid = lo + (hi - lo + 1) / 2;
                Big *t = big_mul_pequeno(bb, mid);
                Big *ts = big_novo(); big_reserva(ts, t->n + d);
                for (int i = 0; i < d; i++) ts->m[ts->n++] = 0;
                for (int i = 0; i < t->n; i++) ts->m[ts->n++] = t->m[i];
                ts->sinal = ts->n ? 1 : 0; big_aparar(ts);
                int c = big_cmp_abs(ts, r);
                big_liberar(t); big_liberar(ts);
                if (c <= 0) lo = mid; else hi = mid - 1;
            }
            if (lo) {
                Big *t = big_mul_pequeno(bb, lo);
                Big *ts = big_novo(); big_reserva(ts, t->n + d);
                for (int i = 0; i < d; i++) ts->m[ts->n++] = 0;
                for (int i = 0; i < t->n; i++) ts->m[ts->n++] = t->m[i];
                ts->sinal = ts->n ? 1 : 0; big_aparar(ts);
                Big *nr = big_sub_abs(r, ts, 1);
                big_liberar(r); big_liberar(t); big_liberar(ts);
                r = nr;
                q->m[d] = lo;
            }
        }
        q->sinal = 1; big_aparar(q);
    } else {
        big_liberar(r); r = big_copia(aa); if (r->n) r->sinal = 1;
    }
    q->sinal = q->n ? a->sinal * b->sinal : 0;
    r->sinal = r->n ? a->sinal : 0;
    big_liberar(aa); big_liberar(bb);
    *q_out = q; *r_out = r;
}

/* ================= valores ================= */
typedef enum { T_NULO, T_BOOL, T_INT, T_BIG, T_REAL, T_TEXTO, T_LISTA, T_DICIO } Tipo;
struct Valor {
    Tipo t;
    int ref;
    int imortal;
    union {
        int b;
        int64_t i;
        Big *big;
        double d;
        struct { char *s; size_t n; } txt;
        struct { Valor **itens; int n, cap; } lista;
        struct { char **chaves; Valor **vals; int n, cap; } dicio;
    } u;
};

static Valor *valor_novo(Tipo t) { Valor *v = xmalloc(sizeof(Valor)); memset(v, 0, sizeof *v); v->t = t; v->ref = 1; return v; }
static Valor NULO_ESTATICO = { T_NULO, 1000000, 1, { .i = 0 } };
static Valor VERD_ESTATICO = { T_BOOL, 1000000, 1, { .b = 1 } };
static Valor FALSO_ESTATICO = { T_BOOL, 1000000, 1, { .b = 0 } };

Valor *v_nulo(void) { return &NULO_ESTATICO; }
Valor *v_bool(int b) { return b ? &VERD_ESTATICO : &FALSO_ESTATICO; }
Valor *v_int(int64_t i) { Valor *v = valor_novo(T_INT); v->u.i = i; return v; }
Valor *v_real(double d) { Valor *v = valor_novo(T_REAL); v->u.d = d; return v; }
Valor *v_texto_n(const char *s, size_t n) { Valor *v = valor_novo(T_TEXTO); v->u.txt.s = xstrdup_n(s, n); v->u.txt.n = n; return v; }
Valor *v_texto(const char *s) { return v_texto_n(s, strlen(s)); }
Valor *v_lista(void) { return valor_novo(T_LISTA); }
Valor *v_dicio(void) { return valor_novo(T_DICIO); }
static Valor *v_big(Big *b) { /* assume posse de b; se couber em int64, simplifica */
    if (b->n <= 2) {
        char *s = big_para_texto(b);
        char *fim; long long x = strtoll(s, &fim, 10);
        if (*fim == 0) { /* confere se a volta e exata */
            char conf[32]; snprintf(conf, sizeof conf, "%lld", x);
            if (strcmp(conf, s) == 0) { free(s); big_liberar(b); return v_int((int64_t)x); }
        }
        free(s);
    }
    Valor *v = valor_novo(T_BIG); v->u.big = b; return v;
}
Valor *v_big_de_texto(const char *decimal) { return v_big(big_de_texto_dec(decimal)); }

void v_incref(Valor *v) { if (v && !v->imortal) v->ref++; }
void v_decref(Valor *v) {
    if (!v || v->imortal) return;
    if (--v->ref > 0) return;
    switch (v->t) {
        case T_BIG: big_liberar(v->u.big); break;
        case T_TEXTO: free(v->u.txt.s); break;
        case T_LISTA:
            for (int i = 0; i < v->u.lista.n; i++) v_decref(v->u.lista.itens[i]);
            free(v->u.lista.itens); break;
        case T_DICIO:
            for (int i = 0; i < v->u.dicio.n; i++) { free(v->u.dicio.chaves[i]); v_decref(v->u.dicio.vals[i]); }
            free(v->u.dicio.chaves); free(v->u.dicio.vals); break;
        default: break;
    }
    free(v);
}

void v_lista_adicionar(Valor *lista, Valor *item) {
    if (lista->u.lista.n == lista->u.lista.cap) {
        lista->u.lista.cap = lista->u.lista.cap ? lista->u.lista.cap * 2 : 8;
        lista->u.lista.itens = xrealloc(lista->u.lista.itens, sizeof(Valor *) * lista->u.lista.cap);
    }
    lista->u.lista.itens[lista->u.lista.n++] = item;
    v_incref(item);
}
static int dicio_buscar(Valor *d, const char *chave) {
    for (int i = 0; i < d->u.dicio.n; i++) if (strcmp(d->u.dicio.chaves[i], chave) == 0) return i;
    return -1;
}
static void dicio_definir(Valor *d, const char *chave, Valor *val) {
    int i = dicio_buscar(d, chave);
    if (i >= 0) { v_decref(d->u.dicio.vals[i]); d->u.dicio.vals[i] = val; v_incref(val); return; }
    if (d->u.dicio.n == d->u.dicio.cap) {
        d->u.dicio.cap = d->u.dicio.cap ? d->u.dicio.cap * 2 : 8;
        d->u.dicio.chaves = xrealloc(d->u.dicio.chaves, sizeof(char *) * d->u.dicio.cap);
        d->u.dicio.vals = xrealloc(d->u.dicio.vals, sizeof(Valor *) * d->u.dicio.cap);
    }
    d->u.dicio.chaves[d->u.dicio.n] = xstrdup(chave);
    d->u.dicio.vals[d->u.dicio.n] = val;
    d->u.dicio.n++;
    v_incref(val);
}

/* ================= erros ================= */
void erro(const char *msg) {
    free(erro_msg);
    if (linha_atual > 0) {
        size_t n = strlen(msg) + 32;
        erro_msg = xmalloc(n);
        snprintf(erro_msg, n, "linha %d: %s", linha_atual, msg);
    } else erro_msg = xstrdup(msg);
    if (try_topo) longjmp(try_topo->jb, 1);
    printf("Erro: %s\n", erro_msg);
    exit(1);
}
void erro_fmt(const char *formato, ...) {
    char buf[1024];
    va_list ap; va_start(ap, formato);
    vsnprintf(buf, sizeof buf, formato, ap);
    va_end(ap);
    erro(buf);
}
void erro_fatal_sem_linha(const char *msg) { printf("Erro: %s\n", msg); exit(1); }

/* ================= texto util (UTF-8) ================= */
static int utf8_len(const char *s, size_t n) { /* numero de codepoints */
    int total = 0;
    for (size_t i = 0; i < n; i++) if ((s[i] & 0xC0) != 0x80) total++;
    return total;
}
static uint32_t utf8_dec(const char *s, size_t *avanco) {
    unsigned char c = (unsigned char)s[0];
    if (c < 0x80) { *avanco = 1; return c; }
    if ((c & 0xE0) == 0xC0) { *avanco = 2; return ((c & 0x1F) << 6) | (s[1] & 0x3F); }
    if ((c & 0xF0) == 0xE0) { *avanco = 3; return ((c & 0x0F) << 12) | ((s[1] & 0x3F) << 6) | (s[2] & 0x3F); }
    *avanco = 4; return ((c & 0x07) << 18) | ((s[1] & 0x3F) << 12) | ((s[2] & 0x3F) << 6) | (s[3] & 0x3F);
}
static size_t utf8_enc(uint32_t cp, char *out) {
    if (cp < 0x80) { out[0] = (char)cp; return 1; }
    if (cp < 0x800) { out[0] = (char)(0xC0 | (cp >> 6)); out[1] = (char)(0x80 | (cp & 0x3F)); return 2; }
    if (cp < 0x10000) { out[0] = (char)(0xE0 | (cp >> 12)); out[1] = (char)(0x80 | ((cp >> 6) & 0x3F)); out[2] = (char)(0x80 | (cp & 0x3F)); return 3; }
    out[0] = (char)(0xF0 | (cp >> 18)); out[1] = (char)(0x80 | ((cp >> 12) & 0x3F)); out[2] = (char)(0x80 | ((cp >> 6) & 0x3F)); out[3] = (char)(0x80 | (cp & 0x3F)); return 4;
}
/* deslocamento em bytes do codepoint de indice k (ou -1) */
static long utf8_desloc(const char *s, size_t n, long k) {
    long idx = 0; size_t i = 0;
    while (i < n) { if (idx == k) return (long)i; size_t av; utf8_dec(s + i, &av); i += av; idx++; }
    return idx == k ? (long)n : -1;
}

typedef struct { char *buf; size_t n, cap; } SB;
static void sb_init(SB *sb) { sb->cap = 64; sb->n = 0; sb->buf = xmalloc(sb->cap); sb->buf[0] = 0; }
static void sb_addn(SB *sb, const char *s, size_t n) {
    if (sb->n + n + 1 > sb->cap) { while (sb->n + n + 1 > sb->cap) sb->cap *= 2; sb->buf = xrealloc(sb->buf, sb->cap); }
    memcpy(sb->buf + sb->n, s, n); sb->n += n; sb->buf[sb->n] = 0;
}
static void sb_add(SB *sb, const char *s) { sb_addn(sb, s, strlen(s)); }
static void sb_addc(SB *sb, char c) { sb_addn(sb, &c, 1); }

/* fmt de numero real: menor precisao que faz a volta exata (como o
 * repr do Python); inteiro-valued vira inteiro, igual aos motores. */
static void fmt_real_sb(SB *sb, double d) {
    if (d == floor(d) && fabs(d) < 9e15) { char tmp[64]; snprintf(tmp, sizeof tmp, "%lld", (long long)d); sb_add(sb, tmp); return; }
    char tmp[64];
    for (int prec = 1; prec <= 17; prec++) {
        snprintf(tmp, sizeof tmp, "%.*g", prec, d);
        if (strtod(tmp, NULL) == d) break;
    }
    sb_add(sb, tmp);
}
static void fmt_sb(SB *sb, Valor *v) {
    char tmp[64];
    switch (v->t) {
        case T_NULO: sb_add(sb, "None"); break;
        case T_BOOL: sb_add(sb, v->u.b ? "verdadeiro" : "falso"); break;
        case T_INT: snprintf(tmp, sizeof tmp, "%lld", (long long)v->u.i); sb_add(sb, tmp); break;
        case T_BIG: { char *s = big_para_texto(v->u.big); sb_add(sb, s); free(s); } break;
        case T_REAL: fmt_real_sb(sb, v->u.d); break;
        case T_TEXTO: sb_addn(sb, v->u.txt.s, v->u.txt.n); break;
        case T_LISTA:
            sb_addc(sb, '[');
            for (int i = 0; i < v->u.lista.n; i++) { if (i) sb_add(sb, ", "); fmt_sb(sb, v->u.lista.itens[i]); }
            sb_addc(sb, ']'); break;
        case T_DICIO:
            sb_addc(sb, '{');
            for (int i = 0; i < v->u.dicio.n; i++) {
                if (i) sb_add(sb, ", ");
                sb_addc(sb, '"'); sb_add(sb, v->u.dicio.chaves[i]); sb_add(sb, "\": ");
                fmt_sb(sb, v->u.dicio.vals[i]);
            }
            sb_addc(sb, '}'); break;
    }
}
char *v_fmt(Valor *v) { SB sb; sb_init(&sb); fmt_sb(&sb, v); return sb.buf; }

int v_verdade(Valor *v) {
    switch (v->t) {
        case T_NULO: return 0;
        case T_BOOL: return v->u.b;
        case T_INT: return v->u.i != 0;
        case T_BIG: return v->u.big->sinal != 0;
        case T_REAL: return v->u.d != 0.0;
        case T_TEXTO: return v->u.txt.n > 0;
        case T_LISTA: return v->u.lista.n > 0;
        case T_DICIO: return v->u.dicio.n > 0;
    }
    return 0;
}
static int eh_num(Valor *v) { return v->t == T_INT || v->t == T_BIG || v->t == T_REAL; }
static double como_double(Valor *v) {
    if (v->t == T_INT) return (double)v->u.i;
    if (v->t == T_BIG) return big_para_double(v->u.big);
    if (v->t == T_REAL) return v->u.d;
    if (v->t == T_BOOL) return v->u.b ? 1 : 0;
    return 0;
}
static Big *para_big(Valor *v) {
    if (v->t == T_BIG) return big_copia(v->u.big);
    return big_de_i64(v->u.i);
}
int v_igual(Valor *a, Valor *b) {
    if (eh_num(a) && eh_num(b)) {
        if (a->t == T_REAL || b->t == T_REAL) return como_double(a) == como_double(b);
        Big *ba = para_big(a), *bb = para_big(b);
        int r = big_cmp(ba, bb) == 0;
        big_liberar(ba); big_liberar(bb); return r;
    }
    if (a->t != b->t) return 0;
    switch (a->t) {
        case T_NULO: return 1;
        case T_BOOL: return a->u.b == b->u.b;
        case T_TEXTO: return a->u.txt.n == b->u.txt.n && memcmp(a->u.txt.s, b->u.txt.s, a->u.txt.n) == 0;
        case T_LISTA:
            if (a->u.lista.n != b->u.lista.n) return 0;
            for (int i = 0; i < a->u.lista.n; i++) if (!v_igual(a->u.lista.itens[i], b->u.lista.itens[i])) return 0;
            return 1;
        case T_DICIO:
            if (a->u.dicio.n != b->u.dicio.n) return 0;
            for (int i = 0; i < a->u.dicio.n; i++) {
                int j = dicio_buscar(b, a->u.dicio.chaves[i]);
                if (j < 0 || !v_igual(a->u.dicio.vals[i], b->u.dicio.vals[j])) return 0;
            }
            return 1;
    }
    return 0;
}
int v_cmp(Valor *a, Valor *b) {
    if (eh_num(a) && eh_num(b)) {
        if (a->t == T_REAL || b->t == T_REAL) { double x = como_double(a), y = como_double(b); return x < y ? -1 : x > y ? 1 : 0; }
        Big *ba = para_big(a), *bb = para_big(b);
        int r = big_cmp(ba, bb);
        big_liberar(ba); big_liberar(bb); return r;
    }
    if (a->t == T_TEXTO && b->t == T_TEXTO) {
        size_t n = a->u.txt.n < b->u.txt.n ? a->u.txt.n : b->u.txt.n;
        int c = memcmp(a->u.txt.s, b->u.txt.s, n);
        if (c) return c < 0 ? -1 : 1;
        return a->u.txt.n < b->u.txt.n ? -1 : a->u.txt.n > b->u.txt.n ? 1 : 0;
    }
    if (a->t == T_BOOL && b->t == T_BOOL) return a->u.b - b->u.b;
    if (a->t == T_LISTA && b->t == T_LISTA) {
        int n = a->u.lista.n < b->u.lista.n ? a->u.lista.n : b->u.lista.n;
        for (int i = 0; i < n; i++) { int c = v_cmp(a->u.lista.itens[i], b->u.lista.itens[i]); if (c) return c; }
        return a->u.lista.n - b->u.lista.n;
    }
    erro("operacao nao suportada entre esses tipos");
    return 0;
}

/* ================= operacoes ================= */
static Valor *binop_int(const char *op, Valor *a, Valor *b) {
    /* caminho inteiro: int64 com promocao para bigint no estouro */
    Big *ba = NULL, *bb = NULL;
    int64_t x = a->t == T_INT ? a->u.i : 0, y = b->t == T_INT ? b->u.i : 0;
    if (a->t == T_INT && b->t == T_INT) {
        int64_t r;
        if (!strcmp(op, "+") && !__builtin_add_overflow(x, y, &r)) return v_int(r);
        if (!strcmp(op, "-") && !__builtin_sub_overflow(x, y, &r)) return v_int(r);
        if (!strcmp(op, "*") && !__builtin_mul_overflow(x, y, &r)) return v_int(r);
        if (!strcmp(op, "%")) {
            if (y == 0) erro("resto de divisao por zero");
            r = x % y;
            if (r != 0 && ((r < 0) != (y < 0))) r += y;   /* semantica do Python */
            return v_int(r);
        }
        if (!strcmp(op, "/")) { /* tratado fora: divisao vira real */
        }
    }
    ba = para_big(a); bb = para_big(b);
    Valor *res = NULL;
    if (!strcmp(op, "+")) { Big *r = big_soma(ba, bb); res = v_big(r); }
    else if (!strcmp(op, "-")) { Big *r = big_sub(ba, bb); res = v_big(r); }
    else if (!strcmp(op, "*")) { Big *r = big_mul(ba, bb); res = v_big(r); }
    else if (!strcmp(op, "/") || !strcmp(op, "%")) {
        if (bb->sinal == 0) { big_liberar(ba); big_liberar(bb); erro(!strcmp(op, "/") ? "divisao por zero" : "resto de divisao por zero"); }
        Big *q, *r; big_divmod(ba, bb, &q, &r);
        if (!strcmp(op, "/")) {
            if (r->sinal == 0) { big_liberar(r); res = v_big(q); }
            else { double d = big_para_double(ba) / big_para_double(bb); big_liberar(q); big_liberar(r); res = v_real(d); }
        } else {
            /* resto com a semantica do Python (sinal do divisor) */
            if (r->sinal != 0 && ((r->sinal < 0) != (bb->sinal < 0))) { Big *r2 = big_soma(r, bb); big_liberar(r); r = r2; }
            big_liberar(q); res = v_big(r);
        }
    }
    big_liberar(ba); big_liberar(bb);
    return res;
}

Valor *v_binop(const char *op, Valor *a, Valor *b) {
    if (!strcmp(op, "==")) return v_bool(v_igual(a, b));
    if (!strcmp(op, "!=")) return v_bool(!v_igual(a, b));
    if (!strcmp(op, "<")) return v_bool(v_cmp(a, b) < 0);
    if (!strcmp(op, "<=")) return v_bool(v_cmp(a, b) <= 0);
    if (!strcmp(op, ">")) return v_bool(v_cmp(a, b) > 0);
    if (!strcmp(op, ">=")) return v_bool(v_cmp(a, b) >= 0);
    if (!strcmp(op, "+") && (a->t == T_TEXTO || b->t == T_TEXTO)) {
        char *fa = v_fmt(a), *fb = v_fmt(b);
        SB sb; sb_init(&sb); sb_add(&sb, fa); sb_add(&sb, fb);
        free(fa); free(fb);
        Valor *r = v_texto(sb.buf); free(sb.buf); return r;
    }
    if (!strcmp(op, "+") && a->t == T_LISTA && b->t == T_LISTA) {
        Valor *r = v_lista();
        for (int i = 0; i < a->u.lista.n; i++) v_lista_adicionar(r, a->u.lista.itens[i]);
        for (int i = 0; i < b->u.lista.n; i++) v_lista_adicionar(r, b->u.lista.itens[i]);
        return r;
    }
    if (!strcmp(op, "*") && ((a->t == T_TEXTO && b->t == T_INT) || (b->t == T_TEXTO && a->t == T_INT))) {
        Valor *t = a->t == T_TEXTO ? a : b;
        int64_t k = a->t == T_INT ? a->u.i : b->u.i;
        if (k < 0) k = 0;
        SB sb; sb_init(&sb);
        for (int64_t i = 0; i < k; i++) sb_addn(&sb, t->u.txt.s, t->u.txt.n);
        Valor *r = v_texto(sb.buf); free(sb.buf); return r;
    }
    if (eh_num(a) && eh_num(b)) {
        if (a->t == T_REAL || b->t == T_REAL) {
            double x = como_double(a), y = como_double(b), r = 0;
            if (!strcmp(op, "+")) r = x + y;
            else if (!strcmp(op, "-")) r = x - y;
            else if (!strcmp(op, "*")) r = x * y;
            else if (!strcmp(op, "/")) { if (y == 0.0) erro("divisao por zero"); r = x / y; }
            else if (!strcmp(op, "%")) {
                if (y == 0.0) erro("resto de divisao por zero");
                r = fmod(x, y);
                if (r != 0 && ((r < 0) != (y < 0))) r += y;
            } else erro("operacao nao suportada entre esses tipos");
            return v_real(r);
        }
        if (!strcmp(op, "/")) {
            if (b->t == T_INT && b->u.i == 0) erro("divisao por zero");
            if (a->t == T_INT && b->t == T_INT) return v_real((double)a->u.i / (double)b->u.i);
            return binop_int(op, a, b); /* bigint: exata se dividir certinho */
        }
        return binop_int(op, a, b);
    }
    erro("operacao nao suportada entre esses tipos");
    return NULL;
}
Valor *v_neg(Valor *a) {
    if (a->t == T_INT) { if (a->u.i == INT64_MIN) { Big *b = big_de_i64(a->u.i); b->sinal = 1; return v_big(b); } return v_int(-a->u.i); }
    if (a->t == T_BIG) { Big *b = big_copia(a->u.big); b->sinal = -b->sinal; return v_big(b); }
    if (a->t == T_REAL) return v_real(-a->u.d);
    erro("operacao nao suportada entre esses tipos");
    return NULL;
}
Valor *v_nao(Valor *a) { return v_bool(!v_verdade(a)); }

static long indice_int(Valor *idx, Valor *base) {
    if (idx->t == T_INT) return (long)idx->u.i;
    char *f = v_fmt(idx);
    erro_fmt("posicao invalida: %s", f);
    (void)base;
    return -1;
}
Valor *v_indice(Valor *base, Valor *idx) {
    if (base->t == T_DICIO) {
        char *chave = idx->t == T_TEXTO ? xstrdup_n(idx->u.txt.s, idx->u.txt.n) : v_fmt(idx);
        int i = dicio_buscar(base, chave);
        if (i < 0) erro_fmt("chave nao encontrada: %s", chave);
        Valor *r = base->u.dicio.vals[i];
        v_incref(r); free(chave);
        return r;
    }
    if (base->t == T_LISTA) {
        long i = indice_int(idx, base);
        if (i < 0 || i >= base->u.lista.n) { char *f = v_fmt(idx); erro_fmt("posicao invalida: %s", f); }
        Valor *r = base->u.lista.itens[i]; v_incref(r); return r;
    }
    if (base->t == T_TEXTO) {
        long i = indice_int(idx, base);
        long total = utf8_len(base->u.txt.s, base->u.txt.n);
        if (i < 0 || i >= total) { char *f = v_fmt(idx); erro_fmt("posicao invalida: %s", f); }
        long ini = utf8_desloc(base->u.txt.s, base->u.txt.n, i);
        long fim = utf8_desloc(base->u.txt.s, base->u.txt.n, i + 1);
        return v_texto_n(base->u.txt.s + ini, (size_t)(fim - ini));
    }
    if (base->t == T_NULO) erro("valor vazio nao tem posicoes");
    erro("operacao nao suportada entre esses tipos");
    return NULL;
}
void v_atribuir_indice(Valor *base, Valor *idx, Valor *valor) {
    if (base->t == T_DICIO) {
        char *chave = idx->t == T_TEXTO ? xstrdup_n(idx->u.txt.s, idx->u.txt.n) : v_fmt(idx);
        dicio_definir(base, chave, valor);
        free(chave);
        return;
    }
    if (base->t == T_LISTA) {
        long i = indice_int(idx, base);
        if (i < 0 || i >= base->u.lista.n) { char *f = v_fmt(idx); erro_fmt("posicao invalida: %s", f); }
        v_decref(base->u.lista.itens[i]);
        base->u.lista.itens[i] = valor; v_incref(valor);
        return;
    }
    erro("operacao nao suportada entre esses tipos");
}

/* ================= ambientes ================= */
struct Env {
    Env *pai;
    int ref;
    char **nomes;
    Valor **vals;
    int n, cap;
};
Env *env_novo(Env *pai) {
    Env *e = xmalloc(sizeof(Env));
    e->pai = pai; e->ref = 1; e->nomes = NULL; e->vals = NULL; e->n = e->cap = 0;
    if (pai) env_incref(pai);
    return e;
}
void env_incref(Env *e) { if (e) e->ref++; }
void env_decref(Env *e) {
    if (!e || --e->ref > 0) return;
    for (int i = 0; i < e->n; i++) { free(e->nomes[i]); v_decref(e->vals[i]); }
    free(e->nomes); free(e->vals);
    Env *pai = e->pai;
    free(e);
    env_decref(pai);
}
static int env_buscar_local(Env *e, const char *nome) {
    for (int i = 0; i < e->n; i++) if (strcmp(e->nomes[i], nome) == 0) return i;
    return -1;
}
Valor *env_obter(Env *e, const char *nome) {
    for (Env *c = e; c; c = c->pai) {
        int i = env_buscar_local(c, nome);
        if (i >= 0) { Valor *v = c->vals[i]; v_incref(v); return v; }
    }
    erro_fmt("variavel nao definida: %s", nome);
    return NULL;
}
void env_definir(Env *e, const char *nome, Valor *v) {
    int i = env_buscar_local(e, nome);
    if (i >= 0) { v_decref(e->vals[i]); e->vals[i] = v; v_incref(v); return; }
    if (e->n == e->cap) {
        e->cap = e->cap ? e->cap * 2 : 8;
        e->nomes = xrealloc(e->nomes, sizeof(char *) * e->cap);
        e->vals = xrealloc(e->vals, sizeof(Valor *) * e->cap);
    }
    e->nomes[e->n] = xstrdup(nome);
    e->vals[e->n] = v; v_incref(v);
    e->n++;
}
void env_reatribuir(Env *e, const char *nome, Valor *v) {
    for (Env *c = e; c; c = c->pai) {
        int i = env_buscar_local(c, nome);
        if (i >= 0) { v_decref(c->vals[i]); c->vals[i] = v; v_incref(v); return; }
    }
    env_definir(e, nome, v);
}

/* ================= funcoes do usuario ================= */
typedef struct { char *nome; int idx; Env *defenv; int nparams; } FuncReg;
static FuncReg *funcs = NULL;
static int nfuncs = 0, capfuncs = 0;
void registrar_funcao(const char *nome, int idx, Env *defenv, int nparams) {
    for (int i = 0; i < nfuncs; i++) {
        if (strcmp(funcs[i].nome, nome) == 0) {
            env_decref(funcs[i].defenv);
            funcs[i].idx = idx; funcs[i].defenv = defenv; funcs[i].nparams = nparams;
            env_incref(defenv);
            return;
        }
    }
    if (nfuncs == capfuncs) { capfuncs = capfuncs ? capfuncs * 2 : 16; funcs = xrealloc(funcs, sizeof(FuncReg) * capfuncs); }
    funcs[nfuncs].nome = xstrdup(nome);
    funcs[nfuncs].idx = idx; funcs[nfuncs].defenv = defenv; funcs[nfuncs].nparams = nparams;
    env_incref(defenv);
    nfuncs++;
}
Valor *chamar_usuario(const char *nome, Valor **args, int nargs) {
    for (int i = 0; i < nfuncs; i++) {
        if (strcmp(funcs[i].nome, nome) == 0) {
            if (nargs != funcs[i].nparams)
                erro_fmt("%s espera %d argumentos, recebeu %d", nome, funcs[i].nparams, nargs);
            return despachar_funcao(funcs[i].idx, funcs[i].defenv, args, nargs);
        }
    }
    erro_fmt("funcao nao definida: %s", nome);
    return NULL;
}

/* ================= iteracao ================= */
struct Iter { Valor *col; int pos; };
Iter *iter_novo(Valor *colecao) {
    if (colecao->t != T_LISTA && colecao->t != T_TEXTO && colecao->t != T_DICIO)
        erro("operacao nao suportada entre esses tipos");
    Iter *it = xmalloc(sizeof(Iter));
    it->col = colecao; v_incref(colecao); it->pos = 0;
    return it;
}
Valor *iter_proximo(Iter *it) {
    Valor *c = it->col;
    if (c->t == T_LISTA) {
        if (it->pos >= c->u.lista.n) return NULL;
        Valor *r = c->u.lista.itens[it->pos++]; v_incref(r); return r;
    }
    if (c->t == T_DICIO) {
        if (it->pos >= c->u.dicio.n) return NULL;
        return v_texto(c->u.dicio.chaves[it->pos++]);
    }
    long total = utf8_len(c->u.txt.s, c->u.txt.n);
    if (it->pos >= total) return NULL;
    long ini = utf8_desloc(c->u.txt.s, c->u.txt.n, it->pos);
    long fim = utf8_desloc(c->u.txt.s, c->u.txt.n, it->pos + 1);
    it->pos++;
    return v_texto_n(c->u.txt.s + ini, (size_t)(fim - ini));
}
void iter_liberar(Iter *it) { v_decref(it->col); free(it); }

/* ================= inicio ================= */
static int g_nargs = 0;
static char **g_args = NULL;
void rt_init(int argc, char **argv) {
    g_nargs = argc > 1 ? argc - 1 : 0;
    g_args = argv + 1;
    (void)g_nargs;
}

/* ================= JSON ================= */
static void json_escapar_sb(SB *sb, const char *s, size_t n) {
    sb_addc(sb, '"');
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        switch (c) {
            case '"': sb_add(sb, "\\\""); break;
            case '\\': sb_add(sb, "\\\\"); break;
            case '\n': sb_add(sb, "\\n"); break;
            case '\r': sb_add(sb, "\\r"); break;
            case '\t': sb_add(sb, "\\t"); break;
            case '\b': sb_add(sb, "\\b"); break;
            case '\f': sb_add(sb, "\\f"); break;
            default:
                if (c < 0x20) { char tmp[8]; snprintf(tmp, sizeof tmp, "\\u%04x", c); sb_add(sb, tmp); }
                else sb_addc(sb, (char)c);
        }
    }
    sb_addc(sb, '"');
}
static void json_sb(SB *sb, Valor *v) {
    switch (v->t) {
        case T_NULO: sb_add(sb, "null"); break;
        case T_BOOL: sb_add(sb, v->u.b ? "true" : "false"); break;
        case T_INT: { char tmp[32]; snprintf(tmp, sizeof tmp, "%lld", (long long)v->u.i); sb_add(sb, tmp); } break;
        case T_BIG: { char *s = big_para_texto(v->u.big); sb_add(sb, s); free(s); } break;
        case T_REAL: {
            /* dumps do Python: repr do float, sempre com '.' ou expoente */
            if (!isfinite(v->u.d)) { sb_add(sb, "null"); break; }
            char tmp[64];
            for (int prec = 1; prec <= 17; prec++) { snprintf(tmp, sizeof tmp, "%.*g", prec, v->u.d); if (strtod(tmp, NULL) == v->u.d) break; }
            sb_add(sb, tmp);
            if (!strchr(tmp, '.') && !strchr(tmp, 'e') && !strchr(tmp, 'E')) sb_add(sb, ".0");
        } break;
        case T_TEXTO: json_escapar_sb(sb, v->u.txt.s, v->u.txt.n); break;
        case T_LISTA:
            sb_addc(sb, '[');
            for (int i = 0; i < v->u.lista.n; i++) { if (i) sb_add(sb, ", "); json_sb(sb, v->u.lista.itens[i]); }
            sb_addc(sb, ']'); break;
        case T_DICIO:
            sb_addc(sb, '{');
            for (int i = 0; i < v->u.dicio.n; i++) {
                if (i) sb_add(sb, ", ");
                json_escapar_sb(sb, v->u.dicio.chaves[i], strlen(v->u.dicio.chaves[i]));
                sb_add(sb, ": ");
                json_sb(sb, v->u.dicio.vals[i]);
            }
            sb_addc(sb, '}'); break;
    }
}

typedef struct { const char *s; size_t pos, n; int falhou; } JParser;
static void jp_pular(JParser *p) { while (p->pos < p->n && (p->s[p->pos] == ' ' || p->s[p->pos] == '\t' || p->s[p->pos] == '\n' || p->s[p->pos] == '\r')) p->pos++; }
static Valor *jp_valor(JParser *p);
static Valor *jp_texto(JParser *p) {
    if (p->s[p->pos] != '"') { p->falhou = 1; return v_nulo(); }
    p->pos++;
    SB sb; sb_init(&sb);
    while (p->pos < p->n && p->s[p->pos] != '"') {
        char c = p->s[p->pos++];
        if (c == '\\' && p->pos < p->n) {
            char e = p->s[p->pos++];
            switch (e) {
                case 'n': sb_addc(&sb, '\n'); break;
                case 't': sb_addc(&sb, '\t'); break;
                case 'r': sb_addc(&sb, '\r'); break;
                case 'b': sb_addc(&sb, '\b'); break;
                case 'f': sb_addc(&sb, '\f'); break;
                case '/': sb_addc(&sb, '/'); break;
                case '\\': sb_addc(&sb, '\\'); break;
                case '"': sb_addc(&sb, '"'); break;
                case 'u': {
                    if (p->pos + 4 > p->n) { p->falhou = 1; break; }
                    unsigned cp = 0;
                    for (int i = 0; i < 4; i++) { char h = p->s[p->pos++]; cp = cp * 16 + (unsigned)(isdigit((unsigned char)h) ? h - '0' : (h >= 'a' && h <= 'f') ? h - 'a' + 10 : (h >= 'A' && h <= 'F') ? h - 'A' + 10 : 0); }
                    if (cp >= 0xD800 && cp <= 0xDBFF && p->pos + 6 <= p->n && p->s[p->pos] == '\\' && p->s[p->pos + 1] == 'u') {
                        p->pos += 2; unsigned lo = 0;
                        for (int i = 0; i < 4; i++) { char h = p->s[p->pos++]; lo = lo * 16 + (unsigned)(isdigit((unsigned char)h) ? h - '0' : (h >= 'a' && h <= 'f') ? h - 'a' + 10 : h - 'A' + 10); }
                        cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                    }
                    char out[4]; size_t k = utf8_enc(cp, out); sb_addn(&sb, out, k);
                } break;
                default: p->falhou = 1; break;
            }
        } else sb_addc(&sb, c);
        if (p->falhou) break;
    }
    if (p->pos >= p->n) { p->falhou = 1; free(sb.buf); return v_nulo(); }
    p->pos++;
    Valor *r = v_texto_n(sb.buf, sb.n); free(sb.buf);
    return r;
}
static Valor *jp_valor(JParser *p) {
    jp_pular(p);
    if (p->pos >= p->n) { p->falhou = 1; return v_nulo(); }
    char c = p->s[p->pos];
    if (c == '"') return jp_texto(p);
    if (c == '[') {
        p->pos++;
        Valor *l = v_lista();
        jp_pular(p);
        if (p->pos < p->n && p->s[p->pos] == ']') { p->pos++; return l; }
        for (;;) {
            Valor *item = jp_valor(p);
            if (p->falhou) { v_decref(l); return v_nulo(); }
            v_lista_adicionar(l, item); v_decref(item);
            jp_pular(p);
            if (p->pos < p->n && p->s[p->pos] == ',') { p->pos++; continue; }
            if (p->pos < p->n && p->s[p->pos] == ']') { p->pos++; return l; }
            p->falhou = 1; v_decref(l); return v_nulo();
        }
    }
    if (c == '{') {
        p->pos++;
        Valor *d = v_dicio();
        jp_pular(p);
        if (p->pos < p->n && p->s[p->pos] == '}') { p->pos++; return d; }
        for (;;) {
            jp_pular(p);
            Valor *k = jp_texto(p);
            if (p->falhou) { v_decref(k); v_decref(d); return v_nulo(); }
            jp_pular(p);
            if (p->pos >= p->n || p->s[p->pos] != ':') { p->falhou = 1; v_decref(k); v_decref(d); return v_nulo(); }
            p->pos++;
            Valor *val = jp_valor(p);
            if (p->falhou) { v_decref(k); v_decref(d); return v_nulo(); }
            dicio_definir(d, k->u.txt.s, val);
            v_decref(k); v_decref(val);
            jp_pular(p);
            if (p->pos < p->n && p->s[p->pos] == ',') { p->pos++; continue; }
            if (p->pos < p->n && p->s[p->pos] == '}') { p->pos++; return d; }
            p->falhou = 1; v_decref(d); return v_nulo();
        }
    }
    if (!strncmp(p->s + p->pos, "true", 4)) { p->pos += 4; return v_bool(1); }
    if (!strncmp(p->s + p->pos, "false", 5)) { p->pos += 5; return v_bool(0); }
    if (!strncmp(p->s + p->pos, "null", 4)) { p->pos += 4; return v_nulo(); }
    /* numero */
    size_t ini = p->pos;
    if (p->s[p->pos] == '-') p->pos++;
    int real = 0;
    while (p->pos < p->n && (isdigit((unsigned char)p->s[p->pos]) || p->s[p->pos] == '.' || p->s[p->pos] == 'e' || p->s[p->pos] == 'E' || p->s[p->pos] == '+' || p->s[p->pos] == '-')) {
        if (p->s[p->pos] == '.' || p->s[p->pos] == 'e' || p->s[p->pos] == 'E') real = 1;
        p->pos++;
    }
    if (p->pos == ini) { p->falhou = 1; return v_nulo(); }
    char *num = xstrdup_n(p->s + ini, p->pos - ini);
    Valor *r;
    if (real) r = v_real(strtod(num, NULL));
    else r = v_big_de_texto(num);
    free(num);
    return r;
}
static Valor *de_json_impl(const char *s, size_t n) {
    size_t i = 0;
    while (i < n && isspace((unsigned char)s[i])) i++;
    if (i >= n) return v_lista();
    JParser p = { s, 0, n, 0 };
    Valor *r = jp_valor(&p);
    if (p.falhou) { v_decref(r); return v_lista(); }
    jp_pular(&p);
    if (p.pos != p.n) { v_decref(r); return v_lista(); }
    return r;
}

/* ================= caminhos (salvar/carregar confinados) ================= */
static char *normalizar_caminho(const char *caminho) {
    /* resolve "." e ".." lexicalmente; devolve caminho absoluto normalizado */
    char *abs;
    if (caminho[0] == '/') abs = xstrdup(caminho);
    else {
        char cwd[4096];
        if (!getcwd(cwd, sizeof cwd)) return NULL;
        size_t n = strlen(cwd) + strlen(caminho) + 2;
        abs = xmalloc(n);
        snprintf(abs, n, "%s/%s", cwd, caminho);
    }
    /* quebra em componentes */
    char **partes = NULL; int np = 0, capp = 0;
    char *copia = xstrdup(abs);
    char *tok = strtok(copia, "/");
    while (tok) {
        if (strcmp(tok, ".") == 0) { /* pula */ }
        else if (strcmp(tok, "..") == 0) { if (np > 0) free(partes[--np]); }
        else {
            if (np == capp) { capp = capp ? capp * 2 : 16; partes = xrealloc(partes, sizeof(char *) * capp); }
            partes[np++] = xstrdup(tok);
        }
        tok = strtok(NULL, "/");
    }
    free(copia);
    SB sb; sb_init(&sb);
    if (np == 0) sb_addc(&sb, '/');
    for (int i = 0; i < np; i++) { sb_addc(&sb, '/'); sb_add(&sb, partes[i]); free(partes[i]); }
    free(partes); free(abs);
    return sb.buf;
}
static char *caminho_permitido(const char *pedido) {
    const char *base_env = getenv("PROPRIA_BASE_DIR");
    char basebuf[4096];
    const char *base = base_env;
    if (!base || !*base) { if (!getcwd(basebuf, sizeof basebuf)) return NULL; base = basebuf; }
    char *base_norm = normalizar_caminho(base);
    char *alvo;
    if (pedido[0] == '/') alvo = normalizar_caminho(pedido);
    else {
        size_t n = strlen(base_norm) + strlen(pedido) + 2;
        char *junto = xmalloc(n);
        snprintf(junto, n, "%s/%s", base_norm, pedido);
        alvo = normalizar_caminho(junto);
        free(junto);
    }
    size_t bn = strlen(base_norm);
    int ok = strcmp(alvo, base_norm) == 0 || (strncmp(alvo, base_norm, bn) == 0 && alvo[bn] == '/');
    free(base_norm);
    if (!ok) { free(alvo); return NULL; }
    return alvo;
}

static void mkdir_p(const char *caminho) {
    char *c = xstrdup(caminho);
    for (char *p = c + 1; *p; p++) if (*p == '/') { *p = 0; mkdir(c, 0777); *p = '/'; }
    free(c);
}

/* ================= ordenacao estavel (merge sort) ================= */
static void ordenar_mesclar(Valor **a, Valor **tmp, int ini, int fim) {
    if (fim - ini <= 1) return;
    int meio = ini + (fim - ini) / 2;
    ordenar_mesclar(a, tmp, ini, meio);
    ordenar_mesclar(a, tmp, meio, fim);
    int i = ini, j = meio, k = ini;
    while (i < meio && j < fim) tmp[k++] = v_cmp(a[i], a[j]) <= 0 ? a[i++] : a[j++];
    while (i < meio) tmp[k++] = a[i++];
    while (j < fim) tmp[k++] = a[j++];
    for (i = ini; i < fim; i++) a[i] = tmp[i];
}

/* ================= builtins ================= */
static const char *SUPORTADOS[] = {
    "leia", "tamanho", "adicionar", "contem", "juntar", "linhas",
    "salvar", "carregar", "dividir", "substituir", "maiusculas",
    "minusculas", "aparar", "comeca_com", "termina_com", "ordenar",
    "inverter", "soma", "maior", "menor", "texto", "numero",
    "para_json", "de_json", "sha256", "agora", "argumentos", "ambiente",
    "chaves", "valores", "tem_chave", "apagar", "remover", NULL
};
int builtin_suportado(const char *nome) {
    for (int i = 0; SUPORTADOS[i]; i++) if (strcmp(SUPORTADOS[i], nome) == 0) return 1;
    return 0;
}
static void exigir(const char *nome, Valor **args, int nargs, int min) {
    if (nargs < min) erro_fmt("%s espera %d argumentos, recebeu %d", nome, min, nargs);
    (void)args;
}
static char *fmt_de(Valor *v) { return v_fmt(v); }

Valor *builtin_chamar(const char *nome, Valor **args, int nargs) {
    if (!strcmp(nome, "leia")) {
        if (nargs > 0) { char *p = fmt_de(args[0]); fputs(p, stdout); free(p); }
        fflush(stdout);
        char *linha = NULL; size_t cap = 0; ssize_t lido = getline(&linha, &cap, stdin);
        if (lido < 0) { free(linha); return v_texto(""); }
        while (lido > 0 && (linha[lido - 1] == '\n' || linha[lido - 1] == '\r')) linha[--lido] = 0;
        Valor *r = v_texto_n(linha, (size_t)lido); free(linha); return r;
    }
    if (!strcmp(nome, "tamanho")) {
        exigir(nome, args, nargs, 1);
        Valor *v = args[0];
        if (v->t == T_TEXTO) return v_int(utf8_len(v->u.txt.s, v->u.txt.n));
        if (v->t == T_LISTA) return v_int(v->u.lista.n);
        if (v->t == T_DICIO) return v_int(v->u.dicio.n);
        erro("operacao nao suportada entre esses tipos");
    }
    if (!strcmp(nome, "adicionar")) {
        exigir(nome, args, nargs, 2);
        if (args[0]->t != T_LISTA) erro("operacao nao suportada entre esses tipos");
        v_lista_adicionar(args[0], args[1]);
        v_incref(args[0]); return args[0];
    }
    if (!strcmp(nome, "contem")) {
        exigir(nome, args, nargs, 2);
        Valor *c = args[0], *item = args[1];
        if (c->t == T_LISTA) { for (int i = 0; i < c->u.lista.n; i++) if (v_igual(c->u.lista.itens[i], item)) return v_bool(1); return v_bool(0); }
        if (c->t == T_TEXTO) { char *agulha = fmt_de(item); int r = strstr(c->u.txt.s, agulha) != NULL; free(agulha); return v_bool(r); }
        if (c->t == T_DICIO) { int aloc = item->t != T_TEXTO; char *chave = aloc ? fmt_de(item) : item->u.txt.s; int r = dicio_buscar(c, chave) >= 0; if (aloc) free(chave); return v_bool(r); }
        erro("operacao nao suportada entre esses tipos");
    }
    if (!strcmp(nome, "juntar")) {
        exigir(nome, args, nargs, 2);
        if (args[0]->t != T_LISTA) erro("operacao nao suportada entre esses tipos");
        char *sep = fmt_de(args[1]);
        SB sb; sb_init(&sb);
        for (int i = 0; i < args[0]->u.lista.n; i++) { if (i) sb_add(&sb, sep); char *f = fmt_de(args[0]->u.lista.itens[i]); sb_add(&sb, f); free(f); }
        free(sep);
        Valor *r = v_texto(sb.buf); free(sb.buf); return r;
    }
    if (!strcmp(nome, "linhas")) {
        exigir(nome, args, nargs, 1);
        char *s = fmt_de(args[0]);
        Valor *l = v_lista();
        char *p = s;
        for (;;) {
            char *nl = strchr(p, '\n');
            size_t n = nl ? (size_t)(nl - p) : strlen(p);
            if (n > 0) { Valor *item = v_texto_n(p, n); v_lista_adicionar(l, item); v_decref(item); }
            if (!nl) break;
            p = nl + 1;
        }
        free(s); return l;
    }
    if (!strcmp(nome, "salvar")) {
        exigir(nome, args, nargs, 2);
        char *pedido = fmt_de(args[0]);
        char *conteudo = fmt_de(args[1]);
        char *caminho = caminho_permitido(pedido);
        free(pedido);
        if (!caminho) { free(conteudo); return v_bool(0); }
        mkdir_p(caminho);
        FILE *f = fopen(caminho, "w");
        free(caminho);
        if (!f) { free(conteudo); return v_bool(0); }
        fputs(conteudo, f);
        int ok = fclose(f) == 0;
        free(conteudo);
        return v_bool(ok);
    }
    if (!strcmp(nome, "carregar")) {
        exigir(nome, args, nargs, 1);
        char *pedido = fmt_de(args[0]);
        char *caminho = caminho_permitido(pedido);
        if (!caminho) erro_fmt("caminho fora da pasta permitida: %s", pedido);
        free(pedido);
        FILE *f = fopen(caminho, "rb");
        free(caminho);
        if (!f) return v_texto("");
        SB sb; sb_init(&sb);
        char bloco[8192]; size_t l;
        while ((l = fread(bloco, 1, sizeof bloco, f)) > 0) sb_addn(&sb, bloco, l);
        fclose(f);
        Valor *r = v_texto_n(sb.buf, sb.n); free(sb.buf); return r;
    }
    if (!strcmp(nome, "dividir")) {
        exigir(nome, args, nargs, 2);
        char *s = fmt_de(args[0]), *sep = fmt_de(args[1]);
        if (!*sep) { free(s); free(sep); erro("empty separator"); }
        Valor *l = v_lista();
        size_t sl = strlen(sep);
        char *p = s;
        for (;;) {
            char *achou = strstr(p, sep);
            Valor *item = achou ? v_texto_n(p, (size_t)(achou - p)) : v_texto(p);
            v_lista_adicionar(l, item); v_decref(item);
            if (!achou) break;
            p = achou + sl;
        }
        free(s); free(sep); return l;
    }
    if (!strcmp(nome, "substituir")) {
        exigir(nome, args, nargs, 3);
        char *s = fmt_de(args[0]), *de = fmt_de(args[1]), *para = fmt_de(args[2]);
        if (!*de) { free(de); free(para); Valor *r = v_texto(s); free(s); return r; }
        SB sb; sb_init(&sb);
        size_t dl = strlen(de);
        char *p = s;
        for (;;) {
            char *achou = strstr(p, de);
            if (!achou) { sb_add(&sb, p); break; }
            sb_addn(&sb, p, (size_t)(achou - p));
            sb_add(&sb, para);
            p = achou + dl;
        }
        free(s); free(de); free(para);
        Valor *r = v_texto(sb.buf); free(sb.buf); return r;
    }
    if (!strcmp(nome, "maiusculas") || !strcmp(nome, "minusculas")) {
        exigir(nome, args, nargs, 1);
        int subir = nome[0] == 'm' && nome[1] == 'a';
        char *s = fmt_de(args[0]);
        SB sb; sb_init(&sb);
        size_t i = 0, n = strlen(s);
        while (i < n) {
            size_t av; uint32_t cp = utf8_dec(s + i, &av);
            if (subir) {
                if (cp >= 'a' && cp <= 'z') cp -= 32;
                else if (cp >= 0xE0 && cp <= 0xFE && cp != 0xF7) cp -= 0x20;
                else if (cp == 0xFF) cp = 0x178;
            } else {
                if (cp >= 'A' && cp <= 'Z') cp += 32;
                else if (cp >= 0xC0 && cp <= 0xDE && cp != 0xD7) cp += 0x20;
                else if (cp == 0x178) cp = 0xFF;
            }
            char out[4]; size_t k = utf8_enc(cp, out); sb_addn(&sb, out, k);
            i += av;
        }
        free(s);
        Valor *r = v_texto(sb.buf); free(sb.buf); return r;
    }
    if (!strcmp(nome, "aparar")) {
        exigir(nome, args, nargs, 1);
        char *s = fmt_de(args[0]);
        char *ini = s;
        while (*ini == ' ' || *ini == '\t' || *ini == '\n' || *ini == '\r' || *ini == '\v' || *ini == '\f') ini++;
        char *fim = s + strlen(s);
        while (fim > ini && (fim[-1] == ' ' || fim[-1] == '\t' || fim[-1] == '\n' || fim[-1] == '\r' || fim[-1] == '\v' || fim[-1] == '\f')) fim--;
        Valor *r = v_texto_n(ini, (size_t)(fim - ini));
        free(s); return r;
    }
    if (!strcmp(nome, "comeca_com") || !strcmp(nome, "termina_com")) {
        exigir(nome, args, nargs, 2);
        char *s = fmt_de(args[0]), *p = fmt_de(args[1]);
        int r;
        if (nome[0] == 'c') r = strncmp(s, p, strlen(p)) == 0;
        else { size_t ls = strlen(s), lp = strlen(p); r = lp <= ls && strcmp(s + ls - lp, p) == 0; }
        free(s); free(p); return v_bool(r);
    }
    if (!strcmp(nome, "ordenar")) {
        exigir(nome, args, nargs, 1);
        if (args[0]->t != T_LISTA) erro("operacao nao suportada entre esses tipos");
        Valor *l = v_lista();
        for (int i = 0; i < args[0]->u.lista.n; i++) v_lista_adicionar(l, args[0]->u.lista.itens[i]);
        if (l->u.lista.n > 1) {
            Valor **tmp = xmalloc(sizeof(Valor *) * l->u.lista.n);
            ordenar_mesclar(l->u.lista.itens, tmp, 0, l->u.lista.n);
            free(tmp);
        }
        return l;
    }
    if (!strcmp(nome, "inverter")) {
        exigir(nome, args, nargs, 1);
        if (args[0]->t != T_LISTA) erro("operacao nao suportada entre esses tipos");
        Valor *l = v_lista();
        for (int i = args[0]->u.lista.n - 1; i >= 0; i--) v_lista_adicionar(l, args[0]->u.lista.itens[i]);
        return l;
    }
    if (!strcmp(nome, "soma")) {
        exigir(nome, args, nargs, 1);
        if (args[0]->t != T_LISTA) erro("operacao nao suportada entre esses tipos");
        Valor *total = v_int(0);
        for (int i = 0; i < args[0]->u.lista.n; i++) {
            Valor *novo = v_binop("+", total, args[0]->u.lista.itens[i]);
            v_decref(total); total = novo;
        }
        return total;
    }
    if (!strcmp(nome, "maior") || !strcmp(nome, "menor")) {
        exigir(nome, args, nargs, 1);
        if (args[0]->t != T_LISTA) erro("operacao nao suportada entre esses tipos");
        if (args[0]->u.lista.n == 0) erro_fmt("%s() de lista vazia", nome);
        int quer_maior = nome[1] == 'a';
        Valor *melhor = args[0]->u.lista.itens[0];
        for (int i = 1; i < args[0]->u.lista.n; i++) {
            int c = v_cmp(args[0]->u.lista.itens[i], melhor);
            if (quer_maior ? c > 0 : c < 0) melhor = args[0]->u.lista.itens[i];
        }
        v_incref(melhor); return melhor;
    }
    if (!strcmp(nome, "texto")) { exigir(nome, args, nargs, 1); char *f = fmt_de(args[0]); Valor *r = v_texto(f); free(f); return r; }
    if (!strcmp(nome, "numero")) {
        exigir(nome, args, nargs, 1);
        char *tf = fmt_de(args[0]);
        char *ini = tf;
        while (*ini == ' ' || *ini == '\t' || *ini == '\n' || *ini == '\r') ini++;
        char *fim = ini + strlen(ini);
        while (fim > ini && (fim[-1] == ' ' || fim[-1] == '\t' || fim[-1] == '\n' || fim[-1] == '\r')) *--fim = 0;
        char *bruto = xstrdup(ini);
        free(tf);
        Valor *r;
        if (strchr(bruto, '.')) {
            char *e; double d = strtod(bruto, &e);
            if (e == bruto || *e) erro_fmt("nao e numero: %s", bruto);
            r = v_real(d);
        } else {
            /* inteiro: valida digitos (com sinal) e usa bigint se preciso */
            const char *p = bruto;
            if (*p == '-' || *p == '+') p++;
            if (!*p) erro_fmt("nao e numero: %s", bruto);
            for (const char *q = p; *q; q++) if (!isdigit((unsigned char)*q)) erro_fmt("nao e numero: %s", bruto);
            r = v_big_de_texto(bruto);
        }
        free(bruto); return r;
    }
    if (!strcmp(nome, "para_json")) {
        exigir(nome, args, nargs, 1);
        SB sb; sb_init(&sb); json_sb(&sb, args[0]);
        Valor *r = v_texto(sb.buf); free(sb.buf); return r;
    }
    if (!strcmp(nome, "de_json")) {
        exigir(nome, args, nargs, 1);
        char *s = fmt_de(args[0]);
        Valor *r = de_json_impl(s, strlen(s));
        free(s); return r;
    }
    if (!strcmp(nome, "sha256")) {
        exigir(nome, args, nargs, 1);
        char *s = fmt_de(args[0]);
        unsigned char hash[32];
        SHA256((const unsigned char *)s, strlen(s), hash);
        free(s);
        char hex[65];
        for (int i = 0; i < 32; i++) sprintf(hex + i * 2, "%02x", hash[i]);
        hex[64] = 0;
        return v_texto(hex);
    }
    if (!strcmp(nome, "agora")) {
        char buf[32];
        time_t t = time(NULL);
        struct tm tmv;
        localtime_r(&t, &tmv);
        strftime(buf, sizeof buf, "%Y-%m-%d %H:%M:%S", &tmv);
        return v_texto(buf);
    }
    if (!strcmp(nome, "argumentos")) {
        Valor *l = v_lista();
        for (int i = 0; i < g_nargs; i++) { Valor *a = v_texto(g_args[i]); v_lista_adicionar(l, a); v_decref(a); }
        return l;
    }
    if (!strcmp(nome, "ambiente")) {
        exigir(nome, args, nargs, 1);
        char *n = fmt_de(args[0]);
        const char *v = getenv(n);
        free(n);
        return v_texto(v ? v : "");
    }
    if (!strcmp(nome, "chaves")) {
        exigir(nome, args, nargs, 1);
        if (args[0]->t != T_DICIO) erro("operacao nao suportada entre esses tipos");
        Valor *l = v_lista();
        for (int i = 0; i < args[0]->u.dicio.n; i++) { Valor *k = v_texto(args[0]->u.dicio.chaves[i]); v_lista_adicionar(l, k); v_decref(k); }
        return l;
    }
    if (!strcmp(nome, "valores")) {
        exigir(nome, args, nargs, 1);
        if (args[0]->t != T_DICIO) erro("operacao nao suportada entre esses tipos");
        Valor *l = v_lista();
        for (int i = 0; i < args[0]->u.dicio.n; i++) v_lista_adicionar(l, args[0]->u.dicio.vals[i]);
        return l;
    }
    if (!strcmp(nome, "tem_chave")) {
        exigir(nome, args, nargs, 2);
        if (args[0]->t != T_DICIO) erro("operacao nao suportada entre esses tipos");
        int aloc = args[1]->t != T_TEXTO;
        char *chave = aloc ? fmt_de(args[1]) : args[1]->u.txt.s;
        int r = dicio_buscar(args[0], chave) >= 0;
        if (aloc) free(chave);
        return v_bool(r);
    }
    if (!strcmp(nome, "apagar")) {
        exigir(nome, args, nargs, 2);
        Valor *c = args[0];
        if (c->t == T_DICIO) {
            int aloc = args[1]->t != T_TEXTO;
            char *chave = aloc ? fmt_de(args[1]) : args[1]->u.txt.s;
            int i = dicio_buscar(c, chave);
            if (aloc) free(chave);
            if (i >= 0) {
                free(c->u.dicio.chaves[i]); v_decref(c->u.dicio.vals[i]);
                memmove(&c->u.dicio.chaves[i], &c->u.dicio.chaves[i + 1], sizeof(char *) * (c->u.dicio.n - i - 1));
                memmove(&c->u.dicio.vals[i], &c->u.dicio.vals[i + 1], sizeof(Valor *) * (c->u.dicio.n - i - 1));
                c->u.dicio.n--;
            }
            v_incref(c); return c;
        }
        if (c->t == T_LISTA) {
            for (int i = 0; i < c->u.lista.n; i++) if (v_igual(c->u.lista.itens[i], args[1])) {
                v_decref(c->u.lista.itens[i]);
                memmove(&c->u.lista.itens[i], &c->u.lista.itens[i + 1], sizeof(Valor *) * (c->u.lista.n - i - 1));
                c->u.lista.n--;
                break;
            }
            v_incref(c); return c;
        }
        erro("operacao nao suportada entre esses tipos");
    }
    if (!strcmp(nome, "remover")) {
        exigir(nome, args, nargs, 2);
        Valor *c = args[0];
        if (c->t == T_LISTA) {
            for (int i = 0; i < c->u.lista.n; i++) if (v_igual(c->u.lista.itens[i], args[1])) {
                v_decref(c->u.lista.itens[i]);
                memmove(&c->u.lista.itens[i], &c->u.lista.itens[i + 1], sizeof(Valor *) * (c->u.lista.n - i - 1));
                c->u.lista.n--;
                break;
            }
        }
        v_incref(c); return c;
    }
    erro_fmt("funcao nao definida: %s", nome);
    return NULL;
}
