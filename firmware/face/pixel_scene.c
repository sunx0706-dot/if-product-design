/* 伊芙「画给你看」：见 pixel_scene.h。brain/eve/pixels.py 里有一份一模一样的 Python 画法（测试逐格对比）。 */
#include "pixel_scene.h"

#include <math.h>
#include <string.h>

#define PI 3.14159265f

/* 3×5 小字：每行 3 位（高位在左） */
static const char FONT_CH[] = "0123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ-!?.+ ";
static const uint8_t FONT[][5] = {
    {7, 5, 5, 5, 7}, {2, 6, 2, 2, 7}, {7, 1, 7, 4, 7}, {7, 1, 7, 1, 7}, {5, 5, 7, 1, 1},     /* 0–4 */
    {7, 4, 7, 1, 7}, {7, 4, 7, 5, 7}, {7, 1, 1, 2, 2}, {7, 5, 7, 5, 7}, {7, 5, 7, 1, 7},     /* 5–9 */
    {0, 4, 0, 4, 0},                                                                       /* :（只占左边一列） */
    {2, 5, 7, 5, 5}, {6, 5, 6, 5, 6}, {3, 4, 4, 4, 3}, {6, 5, 5, 5, 6}, {7, 4, 6, 4, 7},     /* A–E */
    {7, 4, 6, 4, 4}, {3, 4, 5, 5, 3}, {5, 5, 7, 5, 5}, {7, 2, 2, 2, 7}, {1, 1, 1, 5, 2},     /* F–J */
    {5, 5, 6, 5, 5}, {4, 4, 4, 4, 7}, {5, 7, 7, 5, 5}, {6, 5, 5, 5, 5}, {2, 5, 5, 5, 2},     /* K–O */
    {6, 5, 6, 4, 4}, {2, 5, 5, 6, 3}, {6, 5, 6, 5, 5}, {3, 4, 2, 1, 6}, {7, 2, 2, 2, 2},     /* P–T */
    {5, 5, 5, 5, 7}, {5, 5, 5, 5, 2}, {5, 5, 7, 7, 5}, {5, 5, 2, 5, 5}, {5, 5, 2, 2, 2},     /* U–Y */
    {7, 1, 2, 4, 7}, {0, 0, 7, 0, 0}, {2, 2, 2, 0, 2}, {6, 1, 2, 0, 2}, {0, 0, 0, 0, 2},     /* Z - ! ? . */
    {0, 2, 7, 2, 0}, {0, 0, 0, 0, 0},                                                      /* + 空格 */
};
static const uint8_t PALETTE[5][3] = {{255, 90, 90}, {255, 209, 102}, {86, 222, 255}, {124, 255, 138}, {255, 140, 240}};

static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }
static float frac(float v) { return v - floorf(v); }

static uint32_t hash32(uint32_t x) {
    x ^= x >> 16;
    x *= 0x7feb352du;
    x ^= x >> 15;
    x *= 0x846ca68bu;
    x ^= x >> 16;
    return x;
}
static float unit(uint32_t h) { return (float)(h & 0xFFFFFFu) / 16777216.0f; }

int pxs_load(pxs_t *s, const uint8_t *d, int len) {
    if (!d || len < 9 || len > PXS_MAX_BYTES || d[0] != 'P' || d[1] != 1 || d[8] > PXS_MAX_ITEMS) return -1;
    pxs_t t;
    memset(&t, 0, sizeof(t));
    t.flags = d[2];
    memcpy(t.bg, d + 3, 3);
    t.seconds = (uint32_t)d[6] | ((uint32_t)d[7] << 8);
    t.n = d[8];
    if (t.seconds == 0 || t.seconds > 3600) return -1;
    int at = 9;
    for (int i = 0; i < t.n; i++) {
        if (at + 10 > len) return -1;
        pxs_item_t *it = &t.items[i];
        it->kind = d[at];
        memcpy(it->rgb, d + at + 1, 3);
        it->anim = d[at + 4];
        uint32_t per = ((uint32_t)d[at + 5] | ((uint32_t)d[at + 6] << 8)) * 10u;
        it->period_ms = (uint16_t)(per > 65535u ? 65535u : per);
        it->dx = (int8_t)d[at + 7] / 100.0f;
        it->dy = (int8_t)d[at + 8] / 100.0f;
        it->np = d[at + 9];
        at += 10;
        if (it->kind < PXS_RECT || it->kind > PXS_TEXT || it->anim >= PXS_ANIMS || it->np > PXS_MAX_PARAMS || at + it->np > len) return -1;
        memcpy(it->p, d + at, it->np);
        at += it->np;
        static const uint8_t NEED[] = {0, 4, 3, 3, 4, 6, 7, 6, 2, 2};
        if (it->np < NEED[it->kind]) return -1;
        if (it->kind == PXS_PARTICLES && it->p[0] >= PXS_PARTICLE_KINDS) return -1;
        if (it->period_ms == 0) it->period_ms = 1000;
    }
    if (at != len) return -1;
    t.active = 1;
    *s = t;
    return 0;
}

void pxs_stop(pxs_t *s) { s->active = 0; }

void pxs_tick(pxs_t *s, uint32_t dt_ms) {
    if (s->active) s->t_ms += dt_ms;
}

int pxs_done(const pxs_t *s) { return s->active && s->t_ms >= s->seconds * 1000u; }

float pxs_alpha(const pxs_t *s) {
    if (!s->active) return 0;
    float in = clampf(s->t_ms / (float)PXS_FADE_MS, 0, 1);
    return in;
}

/* ---------- 画 ---------- */

typedef struct {
    int n;
    float *rgb;                       /* n×n×3，0–1 */
} canvas_t;

static void blend(canvas_t *c, int col, int row, const float rgb[3], float a) {
    if (col < 0 || row < 0 || col >= c->n || row >= c->n || a <= 0) return;
    if (a > 1) a = 1;
    float *p = &c->rgb[(row * c->n + col) * 3];
    for (int i = 0; i < 3; i++) p[i] += (rgb[i] - p[i]) * a;
}

static float P(const pxs_item_t *it, int i) { return it->p[i] / 250.0f; }

static float seg_dist(float px, float py, float ax, float ay, float bx, float by) {
    float vx = bx - ax, vy = by - ay, wx = px - ax, wy = py - ay;
    float l2 = vx * vx + vy * vy;
    float t = l2 > 0 ? clampf((wx * vx + wy * vy) / l2, 0, 1) : 0;
    float dx = wx - t * vx, dy = wy - t * vy;
    return sqrtf(dx * dx + dy * dy);
}

static float edge(float ax, float ay, float bx, float by, float px, float py) { return (bx - ax) * (py - ay) - (by - ay) * (px - ax); }

/* 一个点在不在这个元素里（已经算好动画位移 ox oy、转角 ang、填充量 level） */
static int inside(const pxs_item_t *it, float px, float py, float ox, float oy, float ang, float level, int n) {
    px -= ox;
    py -= oy;
    switch (it->kind) {
    case PXS_RECT:
        return px >= P(it, 0) && px < P(it, 0) + P(it, 2) && py >= P(it, 1) && py < P(it, 1) + P(it, 3);
    case PXS_CIRCLE: {
        float dx = px - P(it, 0), dy = py - P(it, 1);
        return dx * dx + dy * dy <= P(it, 2) * P(it, 2);
    }
    case PXS_RING: {
        float dx = px - P(it, 0), dy = py - P(it, 1);
        return fabsf(sqrtf(dx * dx + dy * dy) - P(it, 2)) <= 0.6f / n;
    }
    case PXS_LINE: {
        float ax = P(it, 0), ay = P(it, 1), bx = P(it, 2), by = P(it, 3);
        if (ang != 0) {               /* 绕起点转（钟的指针） */
            float c = cosf(ang), s = sinf(ang), vx = bx - ax, vy = by - ay;
            bx = ax + vx * c - vy * s;
            by = ay + vx * s + vy * c;
        }
        return seg_dist(px, py, ax, ay, bx, by) <= 0.6f / n;
    }
    case PXS_TRI: {
        float x[3] = {P(it, 0), P(it, 2), P(it, 4)}, y[3] = {P(it, 1), P(it, 3), P(it, 5)};
        if (ang != 0) {               /* 绕三角形中心转 */
            float cx = (x[0] + x[1] + x[2]) / 3, cy = (y[0] + y[1] + y[2]) / 3, c = cosf(ang), s = sinf(ang);
            for (int i = 0; i < 3; i++) {
                float vx = x[i] - cx, vy = y[i] - cy;
                x[i] = cx + vx * c - vy * s;
                y[i] = cy + vx * s + vy * c;
            }
        }
        float e0 = edge(x[0], y[0], x[1], y[1], px, py), e1 = edge(x[1], y[1], x[2], y[2], px, py), e2 = edge(x[2], y[2], x[0], y[0], px, py);
        return (e0 >= 0 && e1 >= 0 && e2 >= 0) || (e0 <= 0 && e1 <= 0 && e2 <= 0);
    }
    case PXS_FILL: {
        float x = P(it, 0), y = P(it, 1), w = P(it, 2), h = P(it, 3);
        if (!(px >= x && px < x + w && py >= y && py < y + h)) return 0;
        switch (it->p[4]) {
        case 0: return py >= y + h * (1 - level);          /* 从下往上满 */
        case 1: return py < y + h * level;                 /* 从上往下满 */
        case 2: return px < x + w * level;                 /* 从左往右 */
        default: return px >= x + w * (1 - level);         /* 从右往左 */
        }
    }
    default:
        return 0;
    }
}

static void draw_glyph(canvas_t *c, char ch, int col, int row, int scale, const float rgb[3], float a) {
    const char *f = strchr(FONT_CH, ch >= 'a' && ch <= 'z' ? ch - 32 : ch);
    if (!f || !ch) return;
    const uint8_t *g = FONT[f - FONT_CH];
    for (int r = 0; r < 5; r++)
        for (int k = 0; k < 3; k++)
            if (g[r] & (4 >> k))
                for (int sy = 0; sy < scale; sy++)
                    for (int sx = 0; sx < scale; sx++) blend(c, col + k * scale + sx, row + r * scale + sy, rgb, a);
}

static void draw_text(canvas_t *c, const char *s, float x, float y, const float rgb[3], float a) {
    int scale = c->n >= 24 ? 2 : 1;
    int col = (int)lroundf(x * c->n), row = (int)lroundf(y * c->n);
    for (; *s; s++) {
        draw_glyph(c, *s, col, row, scale, rgb, a);
        col += (*s == ':' ? 2 : 4) * scale;   /* 冒号窄：字 1 列 + 空 1 列 */
    }
}

static void point(canvas_t *c, float x, float y, const float rgb[3], float a) {
    blend(c, (int)floorf(x * c->n), (int)floorf(y * c->n), rgb, a);
}

static void particles(canvas_t *c, const pxs_item_t *it, int idx, float t, const float base[3], float a) {
    int kind = it->p[0], cnt = it->p[1] > PXS_MAX_PARTICLES ? PXS_MAX_PARTICLES : it->p[1];
    float ax = P(it, 2), ay = P(it, 3), aw = P(it, 4), ah = P(it, 5), ts = t / 1000.0f;
    float rgb[3];
    for (int i = 0; i < cnt; i++) {
        uint32_t h1 = hash32((uint32_t)idx * 7919u + (uint32_t)i * 104729u + 1u), h2 = hash32(h1), h3 = hash32(h2);
        float u1 = unit(h1), u2 = unit(h2), u3 = unit(h3);
        memcpy(rgb, base, sizeof(rgb));
        switch (kind) {
        case PXS_RAIN: {
            float y = ay + ah * frac(u3 + ts * (0.9f + 0.5f * u2)), x = ax + aw * u1;
            point(c, x, y, rgb, a);
            point(c, x, y - 1.0f / c->n, rgb, a * 0.45f);
            break;
        }
        case PXS_SNOW: {
            float y = ay + ah * frac(u3 + ts * (0.12f + 0.1f * u2)), x = ax + aw * frac(u1 + 0.03f * sinf(ts * 1.4f + u2 * 6.28f));
            point(c, x, y, rgb, a);
            break;
        }
        case PXS_STARS: {
            float tw = 0.25f + 0.75f * (0.5f + 0.5f * sinf(ts * (1.5f + 2.5f * u2) + u3 * 6.28f));
            point(c, ax + aw * u1, ay + ah * u3, rgb, a * tw);
            break;
        }
        case PXS_BUBBLES: {
            float life = frac(u3 + ts * (0.2f + 0.2f * u2));
            point(c, ax + aw * frac(u1 + 0.02f * sinf(ts * 3 + u2 * 6.28f)), ay + ah * (1 - life), rgb, a * (life < 0.9f ? 0.8f : (1 - life) * 8));
            break;
        }
        case PXS_CONFETTI: {
            const uint8_t *pc = PALETTE[i % 5];
            for (int k = 0; k < 3; k++) rgb[k] = pc[k] / 255.0f;
            float y = ay + ah * frac(u3 + ts * (0.3f + 0.3f * u2)), x = ax + aw * frac(u1 + 0.04f * sinf(ts * 2.2f + u2 * 6.28f));
            point(c, x, y, rgb, a);
            break;
        }
        case PXS_FIRE: {
            float life = frac(u3 + ts * (0.7f + 0.6f * u2));
            float x = ax + aw * (0.5f + (u1 - 0.5f) * (1 - 0.7f * life)), y = ay + ah * (1 - life);
            /* 底下是给的颜色（一般是黄），往上变红、变暗 */
            rgb[0] = base[0] + (1 - base[0]) * life;
            rgb[1] = base[1] * (1 - life);
            rgb[2] = base[2] * (1 - life);
            point(c, x, y, rgb, a * (1 - life));
            break;
        }
        case PXS_SPARKLE: {
            float ph = ts / 0.5f + u3;
            uint32_t k = (uint32_t)floorf(ph);
            uint32_t hp = hash32(h1 ^ (k * 2654435761u)), hq = hash32(hp);
            float f = frac(ph), tri = f < 0.5f ? f * 2 : (1 - f) * 2;
            point(c, ax + aw * unit(hp), ay + ah * unit(hq), rgb, a * tri);
            break;
        }
        case PXS_FIREWORKS: {
            int b = i % 3;                                     /* 最多同时 3 朵 */
            float ph = ts / 1.8f + b / 3.0f;
            uint32_t cyc = (uint32_t)floorf(ph);
            uint32_t hb = hash32((uint32_t)idx * 31u + (uint32_t)b * 977u + cyc * 7777u);
            float f = frac(ph), cx = ax + aw * (0.2f + 0.6f * unit(hb)), cy = ay + ah * (0.2f + 0.45f * unit(hash32(hb)));
            const uint8_t *pc = PALETTE[hb % 5];
            for (int k = 0; k < 3; k++) rgb[k] = pc[k] / 255.0f;
            float ang = 2 * PI * (float)(i / 3) / (float)((cnt + 2) / 3) + unit(hb) * 6.28f;
            float r = 0.28f * aw * (1 - (1 - f) * (1 - f));
            point(c, cx + r * cosf(ang), cy + r * sinf(ang) + 0.08f * ah * f * f, rgb, a * (1 - f));
            break;
        }
        default:
            break;
        }
    }
}

void pxs_render(const pxs_t *s, int n, uint8_t *out) {
    static float buf[32 * 32 * 3];
    if (n < 1 || n > 32) return;
    canvas_t c = {n, buf};
    for (int i = 0; i < n * n; i++)
        for (int k = 0; k < 3; k++) buf[i * 3 + k] = s->bg[k] / 255.0f;
    if (s->active) {
        float t = (float)s->t_ms, total = s->seconds * 1000.0f;
        float progress = clampf(t / total, 0, 1);
        for (int idx = 0; idx < s->n; idx++) {
            const pxs_item_t *it = &s->items[idx];
            float rgb[3] = {it->rgb[0] / 255.0f, it->rgb[1] / 255.0f, it->rgb[2] / 255.0f};
            float per = (float)it->period_ms, ph = frac(t / per), a = 1, ox = 0, oy = 0, ang = 0;
            switch (it->anim) {
            case PXS_ANIM_BLINK: a = ph < 0.5f ? 1 : 0; break;
            case PXS_ANIM_PULSE: a = 0.35f + 0.65f * (0.5f - 0.5f * cosf(2 * PI * ph)); break;
            case PXS_ANIM_BOUNCE: { float k = 0.5f - 0.5f * cosf(2 * PI * ph); ox = it->dx * k; oy = it->dy * k; break; }
            case PXS_ANIM_SLIDE: ox = it->dx * ph; oy = it->dy * ph; break;
            case PXS_ANIM_SPIN: ang = 2 * PI * ph; break;
            case PXS_ANIM_FADE_IN: a = clampf(t / per, 0, 1); break;
            default: break;
            }
            if (a <= 0) continue;
            if (it->kind == PXS_PARTICLES) {
                particles(&c, it, idx, t, rgb, a);
                continue;
            }
            if (it->kind == PXS_COUNTDOWN || it->kind == PXS_TEXT) {
                char txt[PXS_MAX_PARAMS + 1];
                if (it->kind == PXS_COUNTDOWN) {
                    int left = (int)ceilf((total - t) / 1000.0f);
                    if (left < 0) left = 0;
                    if (left >= 600) {
                        int m = (left + 59) / 60;
                        txt[0] = (char)('0' + m / 10 % 10); txt[1] = (char)('0' + m % 10); txt[2] = 0;
                    } else {
                        txt[0] = (char)('0' + left / 60); txt[1] = ':'; txt[2] = (char)('0' + left % 60 / 10); txt[3] = (char)('0' + left % 10); txt[4] = 0;
                    }
                } else {
                    int k = 0;
                    for (int i = 2; i < it->np; i++) txt[k++] = (char)it->p[i];
                    txt[k] = 0;
                }
                draw_text(&c, txt, P(it, 0) + ox, P(it, 1) + oy, rgb, a);
                continue;
            }
            /* 填充量：从「起始量」到「结束量」，按整段时长走 */
            float level = it->kind == PXS_FILL ? P(it, 5) + (P(it, 6) - P(it, 5)) * progress : 0;
            /* 每格 2×2 个采样点，算盖住了多少 */
            for (int row = 0; row < n; row++)
                for (int col = 0; col < n; col++) {
                    int hit = 0;
                    for (int j = 0; j < 2; j++)
                        for (int i = 0; i < 2; i++) {
                            float px = (col + 0.25f + 0.5f * i) / n, py = (row + 0.25f + 0.5f * j) / n;
                            hit += inside(it, px, py, ox, oy, ang, level, n);
                        }
                    if (hit) blend(&c, col, row, rgb, a * hit / 4.0f);
                }
        }
    }
    for (int i = 0; i < n * n * 3; i++) out[i] = (uint8_t)(clampf(buf[i], 0, 1) * 255.0f + 0.5f);
}
