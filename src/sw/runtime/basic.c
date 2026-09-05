#include <frog/basic.h>
#include <stddef.h>

typedef struct { basic_vm *v; const char *p; unsigned depth; } parser;
static void space(parser *p) { while (*p->p == ' ' || *p->p == '\t' || *p->p == '\r') ++p->p; }
static void fail(parser *p) { p->v->error = 1; }
static char upper(char c) { return c >= 'a' && c <= 'z' ? (char)(c - 'a' + 'A') : c; }
static int letter(char c) { c = upper(c); return c >= 'A' && c <= 'Z'; }
static int finish(parser *p)
{
    space(p);
    if (*p->p && *p->p != '\n') fail(p);
    return !p->v->error;
}
static int word(parser *p, const char *s)
{
    const char *q; space(p); q = p->p;
    while (*s && upper(*q) == *s) { ++q; ++s; }
    if (*s || letter(*q) || (*q >= '0' && *q <= '9') || *q == '_') return 0;
    p->p = q; return 1;
}
static int take(parser *p, char c) { space(p); if (*p->p != c) return 0; ++p->p; return 1; }
static void need(parser *p, char c) { if (!take(p, c)) fail(p); }
static int32_t expression(parser *p);
static uint32_t product(uint32_t a, uint32_t b)
{
    uint32_t n = 0;
    while (b) { if (b & 1u) n += a; a <<= 1; b >>= 1; }
    return n;
}
static int32_t atom(parser *p)
{
    int32_t n = 0; space(p);
    if (++p->depth > 24u) { fail(p); --p->depth; return 0; }
    if (take(p, '(')) { n = expression(p); need(p, ')'); }
    else if (take(p, '-')) n = (int32_t)(0u - (uint32_t)atom(p));
    else if (take(p, '+')) n = atom(p);
    else if (word(p, "KEY")) {
        need(p, '('); need(p, ')');
        if (!p->v->error && p->v->io.key) n = p->v->io.key(p->v->io.context);
    } else if (word(p, "PEEK")) {
        need(p, '('); n = expression(p); need(p, ')');
        if (!p->v->error && p->v->io.peek) n = p->v->io.peek(p->v->io.context, (uint32_t)n);
        else fail(p);
    } else if (take(p, '@')) {
        need(p, '('); n = expression(p); need(p, ')');
        if (n < 0 || n >= BASIC_ARRAY) { fail(p); n = 0; }
        else n = p->v->array[n];
    } else if (letter(*p->p)) n = p->v->vars[upper(*p->p++) - 'A'];
    else if (*p->p >= '0' && *p->p <= '9') {
        uint32_t value = 0;
        while (*p->p >= '0' && *p->p <= '9') {
            unsigned digit = (unsigned)(*p->p++ - '0');
            if (value > 429496729u || (value == 429496729u && digit > 5u)) fail(p);
            value = (value << 3) + (value << 1) + digit;
        }
        n = (int32_t)value;
    } else fail(p);
    --p->depth; return n;
}
static int32_t term(parser *p)
{
    int32_t a = atom(p);
    while (!p->v->error && take(p, '*')) a = (int32_t)product((uint32_t)a, (uint32_t)atom(p));
    return a;
}
static int32_t sum(parser *p)
{
    int32_t a = term(p);
    while (!p->v->error) {
        if (take(p, '+')) a = (int32_t)((uint32_t)a + (uint32_t)term(p));
        else if (take(p, '-')) a = (int32_t)((uint32_t)a - (uint32_t)term(p));
        else break;
    }
    return a;
}
static int32_t expression(parser *p)
{
    int32_t a = sum(p), b;
    if (take(p, '=')) return a == sum(p);
    if (take(p, '<')) {
        if (take(p, '>')) return a != sum(p);
        if (take(p, '=')) return a <= sum(p);
        b = sum(p); return a < b;
    }
    if (take(p, '>')) { if (take(p, '=')) return a >= sum(p); return a > sum(p); }
    return a;
}
static void jump(parser *p, int32_t label)
{
    /* Load enforces sorted, unique labels, so a jump needs at most nine probes. */
    uint32_t low = 0, high = p->v->count;
    while (low < high) {
        uint32_t mid = low + ((high - low) >> 1);
        if (p->v->labels[mid] < (uint32_t)label) low = mid + 1u;
        else high = mid;
    }
    if (low < p->v->count && p->v->labels[low] == (uint32_t)label) { p->v->pc = low; return; }
    fail(p);
}
int basic_load(basic_vm *v, const char *source, basic_io io)
{
    parser p;
    *v = (basic_vm){0}; v->io = io;
    p = (parser){v, source, 0};
    while (*p.p && !v->error) {
        uint32_t label = 0;
        space(&p);
        if (!*p.p) break;
        if (take(&p, '\n')) continue;
        if (*p.p < '0' || *p.p > '9') { fail(&p); break; }
        while (*p.p >= '0' && *p.p <= '9') {
            if (label > 6553u) { fail(&p); break; }
            label = (label << 3) + (label << 1) + (uint32_t)(*p.p++ - '0');
        }
        if (v->error || label > 65535u || v->count >= BASIC_LINES ||
            (v->count && label <= v->labels[v->count - 1u])) { fail(&p); break; }
        v->labels[v->count] = label; v->lines[v->count++] = p.p;
        while (*p.p && *p.p != '\n') ++p.p;
    }
    if (!v->count) v->error = 1;
    return !v->error;
}
void basic_run(basic_vm *v, uint32_t budget)
{
    v->yielded = 0;
    v->wait_ms = 0;
    while (budget-- && !v->error && !v->ended && !v->yielded) {
        parser p; int32_t a, b, c;
        if (v->pc >= v->count) { v->ended = 1; break; }
        v->error_line = v->labels[v->pc];
        p = (parser){v, v->lines[v->pc++], 0}; ++v->statements;
        if (word(&p, "REM")) continue;
        if (word(&p, "LET")) {
            int32_t *dest = NULL;
            if (take(&p, '@')) {
                need(&p, '('); a = expression(&p); need(&p, ')');
                if (a < 0 || a >= BASIC_ARRAY) fail(&p); else dest = &v->array[a];
            } else { space(&p); if (letter(*p.p)) dest = &v->vars[upper(*p.p++) - 'A']; else fail(&p); }
            need(&p, '='); a = expression(&p); if (finish(&p) && dest) *dest = a;
        } else if (word(&p, "IF")) {
            a = expression(&p); if (!word(&p, "THEN")) fail(&p);
            b = expression(&p); if (finish(&p) && a) jump(&p, b);
        } else if (word(&p, "GOTO")) { a = expression(&p); if (finish(&p)) jump(&p, a); }
        else if (word(&p, "POKE")) {
            a = expression(&p); need(&p, ','); b = expression(&p);
            if (finish(&p) && (!v->io.poke || !v->io.poke(v->io.context, (uint32_t)a, (uint32_t)b))) fail(&p);
        } else if (word(&p, "DRAW")) {
            a = expression(&p); need(&p, ','); b = expression(&p); need(&p, ','); c = expression(&p);
            if (finish(&p) && v->io.draw) v->io.draw(v->io.context, a, b, c);
        } else if (word(&p, "STATUS")) {
            a = expression(&p); need(&p, ','); b = expression(&p);
            if (finish(&p) && v->io.status) v->io.status(v->io.context, a, b);
        } else if (word(&p, "PRINT")) {
            const char *text; uint32_t length; char number[12];
            if (take(&p, '"')) {
                text = p.p;
                while (*p.p && *p.p != '\n' && *p.p != '"') ++p.p;
                length = (uint32_t)(p.p - text); need(&p, '"');
            } else {
                space(&p); text = ""; length = 0;
                if (*p.p && *p.p != '\n') {
                    a = expression(&p); uint32_t value = a < 0 ? 0u - (uint32_t)a : (uint32_t)a;
                    unsigned pos = sizeof(number);
                    /* Decimal conversion without RV32M or compiler division helpers. */
                    do {
                        uint32_t q = 0, r = 0;
                        for (int bit = 31; bit >= 0; --bit) {
                            r = (r << 1) | ((value >> (unsigned)bit) & 1u);
                            if (r >= 10) { r -= 10; q |= 1u << (unsigned)bit; }
                        }
                        number[--pos] = (char)('0' + r); value = q;
                    } while (value);
                    if (a < 0) number[--pos] = '-';
                    text = number + pos; length = sizeof(number) - pos;
                }
            }
            if (finish(&p)) {
                if (v->io.print) v->io.print(v->io.context, text, length); else fail(&p);
            }
        } else if (word(&p, "WAIT")) {
            a = expression(&p);
            if (a < 0 || a > 60000) fail(&p);
            if (finish(&p)) { v->wait_ms = (uint32_t)a; v->yielded = 1; }
        } else if (word(&p, "YIELD")) { if (finish(&p)) v->yielded = 1; }
        else if (word(&p, "END")) { if (finish(&p)) v->ended = 1; }
        else fail(&p);
        space(&p); if (*p.p && *p.p != '\n') fail(&p);
    }
}
