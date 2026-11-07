#include "face_engine.h"

#include <math.h>
#include <string.h>

#define EYE_N (sizeof(face_eye_t) / sizeof(float))
#define MOUTH_N (sizeof(face_mouth_t) / sizeof(float))

static uint32_t next_rand(face_engine_t *e) {   /* xorshift32 */
    uint32_t x = e->rng;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return e->rng = x;
}

static void schedule_blink(face_engine_t *e) {
    e->blink_in_ms = FACE_BLINK_MIN_MS + next_rand(e) % (FACE_BLINK_MAX_MS - FACE_BLINK_MIN_MS + 1);
}

static void target_pose(face_id_t id, face_pose_t *p) {
    const face_def_t *f = &FACE_DEFS[id];
    p->l = f->l;
    p->r = f->r;
    p->m = f->m;
    for (int i = 0; i < 3; i++) p->rgb[i] = f->rgb[i];
}

static void lerp(float *a, const float *b, int n, float t) {
    for (int i = 0; i < n; i++) a[i] += (b[i] - a[i]) * t;
}

static float ease(float t) { return t * t * (3 - 2 * t); }    /* 先慢后快再慢 */

static float morph_t(const face_engine_t *e) {
    return e->morph_left_ms ? ease(1.0f - (float)e->morph_left_ms / FACE_MORPH_MS) : 1.0f;
}

/* 不算眨眼、说话、看人的「表情本身」此刻的样子 */
static void base_pose(const face_engine_t *e, face_pose_t *p) {
    target_pose(e->current, p);
    if (e->morph_left_ms) {
        face_pose_t a = e->from;
        float t = morph_t(e);
        lerp((float *)&a.l, (const float *)&p->l, EYE_N, t);
        lerp((float *)&a.r, (const float *)&p->r, EYE_N, t);
        lerp((float *)&a.m, (const float *)&p->m, MOUTH_N, t);
        lerp(a.rgb, p->rgb, 3, t);
        *p = a;
    }
}

void face_init(face_engine_t *e, uint32_t seed) {
    memset(e, 0, sizeof(*e));
    e->current = e->previous = FACE_CALM;
    target_pose(FACE_CALM, &e->from);
    e->brightness = 255;
    e->rng = seed ? seed : 0x1234567u;
    schedule_blink(e);
}

int face_find(const char *name) {
    for (int i = 0; i < FACE_COUNT; i++)
        if (name && strcmp(FACE_DEFS[i].name, name) == 0) return i;
    return -1;
}

const char *face_name(face_id_t id) { return FACE_DEFS[id].name; }

int face_is_safety(const face_engine_t *e) { return FACE_DEFS[e->current].safety; }

int face_is_blinking(const face_engine_t *e) { return e->blink_left_ms > 0; }

void face_set(face_engine_t *e, int id) {
    if (id < 0 || id >= FACE_COUNT || (face_id_t)id == e->current) return;
    face_pose_t now;
    base_pose(e, &now);                      /* 从此刻的样子开始变（变到一半又换也是连续的） */
    e->from = now;
    e->previous = e->current;
    e->current = (face_id_t)id;
    e->blink_left_ms = 0;
    /* 安全相关的样子立刻出现，不变形：一眼就要看到 */
    e->morph_left_ms = (FACE_DEFS[id].safety || FACE_DEFS[e->previous].safety) ? 0 : FACE_MORPH_MS;
}

void face_set_talk(face_engine_t *e, uint8_t level) { e->talk_level = level; }

void face_set_gaze(face_engine_t *e, float dx, float dy) {
    e->gaze_x = fmaxf(-FACE_GAZE_MAX, fminf(FACE_GAZE_MAX, dx));
    e->gaze_y = fmaxf(-FACE_GAZE_UP_MAX, fminf(FACE_GAZE_DOWN_MAX, dy));
}

static float follow(float v, float target, float dt_ms, float tau_ms) {
    return v + (target - v) * (1.0f - expf(-dt_ms / tau_ms));
}

static int blinkable(const face_engine_t *e) {
    const face_def_t *f = &FACE_DEFS[e->current];
    return !f->safety && f->l.rx > 0.5f && f->r.rx > 0.5f && f->l.ry > 1.5f && f->r.ry > 1.5f;   /* 睁着眼才眨 */
}

void face_tick(face_engine_t *e, uint32_t dt_ms) {
    e->morph_left_ms = dt_ms >= e->morph_left_ms ? 0 : e->morph_left_ms - dt_ms;
    float lvl = e->talk_level / 255.0f;
    e->talk_open = follow(e->talk_open, lvl, (float)dt_ms, 45);
    e->talking = follow(e->talking, e->talk_level ? 1.0f : 0.0f, (float)dt_ms, e->talk_level ? 90 : 300);
    e->look_x = follow(e->look_x, e->gaze_x, (float)dt_ms, 120);
    e->look_y = follow(e->look_y, e->gaze_y, (float)dt_ms, 120);
    if (e->blink_left_ms) {
        e->blink_left_ms = dt_ms >= e->blink_left_ms ? 0 : e->blink_left_ms - dt_ms;
        if (!e->blink_left_ms) schedule_blink(e);
        return;
    }
    if (dt_ms >= e->blink_in_ms) {
        if (blinkable(e) && !e->morph_left_ms) e->blink_left_ms = FACE_BLINK_MS;
        else schedule_blink(e);
    } else {
        e->blink_in_ms -= dt_ms;
    }
}

void face_pose(const face_engine_t *e, face_pose_t *p) {
    base_pose(e, p);
    if (face_is_safety(e)) return;
    /* 说话：没有自己嘴的表情，眼睛抬高、下面出现随音量张合的嘴 */
    int has_mouth = FACE_DEFS[e->current].m.ry > 0.05f;
    if (e->talking > 0.001f) {
        float lift = has_mouth ? 0 : FACE_TALK_LIFT * e->talking;
        p->l.cy -= lift;
        p->r.cy -= lift;
        face_mouth_t talk = {FACE_MOUTH_X, FACE_MOUTH_Y, 1.6f, 0.25f + 1.1f * e->talk_open, -9.0f, 0.0f, 0.0f, 0.0f};
        if (!has_mouth) lerp((float *)&p->m, (const float *)&talk, MOUTH_N, e->talking);
        else p->m.ry *= 1.0f + (0.6f * e->talk_open - 0.2f) * e->talking;   /* 自己有嘴（嘟嘴、大笑…）：就是这张嘴跟着音量动 */
    }
    /* 眨眼：眼睛上下压扁、略往下（像眼皮合上），外侧暗灯一起暗掉 */
    if (e->blink_left_ms) {
        float t = 1.0f - (float)e->blink_left_ms / FACE_BLINK_MS;      /* 0 → 1 */
        float b = t < 0.4f ? ease(t / 0.4f) : 1.0f - ease((t - 0.4f) / 0.6f);
        face_eye_t *eyes[2] = {&p->l, &p->r};
        for (int i = 0; i < 2; i++) {
            eyes[i]->cy += 0.5f * b * eyes[i]->ry / 3.6f;
            eyes[i]->ry *= 1.0f - 0.85f * b;
            eyes[i]->glow *= 1.0f - b;
        }
    }
    /* 看人：两只眼睛整体挪过去 */
    p->l.cx += e->look_x; p->r.cx += e->look_x;
    p->l.cy += e->look_y; p->r.cy += e->look_y;
}

/* ---- 画 ---- 和 tools/glow_faces.py 里的 eye_inside / glow_inside / mouth_inside 一模一样 */

static int eye_inside(const face_eye_t *e, float x, float y, float ca, float sa) {
    if (e->rx < 0.05f || e->ry < 0.05f) return 0;
    float dx = x - e->cx, dy = y - e->cy;
    float u = dx * ca + dy * sa, v = -dx * sa + dy * ca;
    if (powf(fabsf(u / e->rx), e->n) + powf(fabsf(v / e->ry), e->n) > 1) return 0;
    if (dy < e->top_off + e->top_slope * dx || dy > e->bot_off + e->bot_slope * dx) return 0;
    float a = dx / e->lo_rx, b = (dy - e->lo_dy) / e->lo_ry;
    if (a * a + b * b <= 1) return 0;
    a = dx / e->hi_rx; b = (dy - e->hi_dy) / e->hi_ry;
    if (a * a + b * b <= 1) return 0;
    if (e->hole_rx > 0.05f) {
        a = (dx - e->hole_dx) / e->hole_rx; b = (dy - e->hole_dy) / e->hole_ry;
        if (a * a + b * b <= 1) return 0;
    }
    return 1;
}

static int glow_inside(const face_eye_t *e, float x, float y) {
    float gx = e->cx + e->glow_dx;
    return e->glow > 0 && e->rx >= 0.05f && x >= gx - 0.5f && x < gx + 0.5f && y >= e->cy - 1.5f && y < e->cy + 1.5f;
}

static int mouth_inside(const face_mouth_t *m, float x, float y) {
    if (m->rx < 0.05f || m->ry < 0.05f) return 0;
    float dx = (x - m->cx) / m->rx, dy = (y - m->cy) / m->ry;
    if (dx * dx + dy * dy > 1 || y - m->cy < m->top_off) return 0;
    if (m->notch > 0.01f) {                       /* 嘟嘴：左边正中间往里凹一块，像个「3」 */
        float a = (x - m->cx + m->rx) / (m->rx * 0.95f * m->notch), b = (y - m->cy) / (m->ry * 0.3f * m->notch);
        if (a * a + b * b <= 1) return 0;
    }
    if (m->hole_rx > 0.05f) {
        float a = (x - m->cx) / m->hole_rx, b = (y - m->cy) / m->hole_ry;
        if (a * a + b * b <= 1) return 0;
    }
    return 1;
}

typedef struct { int c0, c1, r0, r1; } box_t;

static void grow(box_t *b, float x0, float x1, float y0, float y1) {
    int c0 = (int)floorf(x0), c1 = (int)ceilf(x1), r0 = (int)floorf(y0), r1 = (int)ceilf(y1);
    if (c0 < b->c0) b->c0 = c0;
    if (c1 > b->c1) b->c1 = c1;
    if (r0 < b->r0) b->r0 = r0;
    if (r1 > b->r1) b->r1 = r1;
}

static void add_pixels(float acc[], face_id_t id, float alpha) {
    const face_def_t *f = &FACE_DEFS[id];
    for (uint16_t i = 0; i < f->count; i++) {
        const face_pixel_t *p = &f->pixels[i];
        if (p->col >= FACE_GRID || p->row >= FACE_GRID) continue;
        float k = alpha * p->level / 255.0f;
        float *c = &acc[(p->row * FACE_GRID + p->col) * 3];
        c[0] += k * p->r; c[1] += k * p->g; c[2] += k * p->b;
    }
}

void face_render(const face_engine_t *e, uint8_t out[FACE_GRID * FACE_GRID * 3]) {
    static float acc[FACE_GRID * FACE_GRID * 3];
    memset(acc, 0, sizeof(acc));
    face_pose_t p;
    face_pose(e, &p);
    const face_eye_t *eyes[2] = {&p.l, &p.r};
    float ca[2], sa[2];
    box_t bx = {FACE_GRID, -1, FACE_GRID, -1};
    for (int i = 0; i < 2; i++) {
        const face_eye_t *q = eyes[i];
        float a = q->rot * 3.14159265f / 180.0f;
        ca[i] = cosf(a);
        sa[i] = sinf(a);
        if (q->rx < 0.05f) continue;
        float rr = fmaxf(q->rx, q->ry) * 1.42f + 0.5f;            /* 转过的方块也包得住 */
        grow(&bx, q->cx - rr, q->cx + rr, q->cy - rr, q->cy + rr);
        if (q->glow > 0) grow(&bx, q->cx + q->glow_dx - 1, q->cx + q->glow_dx + 1, q->cy - 2, q->cy + 2);
    }
    if (p.m.rx >= 0.05f) grow(&bx, p.m.cx - p.m.rx - 0.5f, p.m.cx + p.m.rx + 0.5f, p.m.cy - p.m.ry - 0.5f, p.m.cy + p.m.ry + 0.5f);
    if (bx.c0 < 0) bx.c0 = 0;
    if (bx.r0 < 0) bx.r0 = 0;
    if (bx.c1 > FACE_GRID - 1) bx.c1 = FACE_GRID - 1;
    if (bx.r1 > FACE_GRID - 1) bx.r1 = FACE_GRID - 1;
    /* 每格 4×4 个采样点：落在眼睛 / 嘴里的比例就是这一格的亮度，外侧暗灯另算 */
    for (int r = bx.r0; r <= bx.r1; r++)
        for (int c = bx.c0; c <= bx.c1; c++) {
            int hit = 0, ghit = 0;
            for (int j = 0; j < FACE_SS; j++)
                for (int i = 0; i < FACE_SS; i++) {
                    float x = c - 0.5f + (i + 0.5f) / FACE_SS, y = r - 0.5f + (j + 0.5f) / FACE_SS;
                    if (eye_inside(&p.l, x, y, ca[0], sa[0]) || eye_inside(&p.r, x, y, ca[1], sa[1]) || mouth_inside(&p.m, x, y))
                        hit++;
                    if (glow_inside(&p.l, x, y) || glow_inside(&p.r, x, y)) ghit++;
                }
            float k = (float)hit / (FACE_SS * FACE_SS) + fmaxf(p.l.glow, p.r.glow) * ghit / (FACE_SS * FACE_SS);
            float *a = &acc[(r * FACE_GRID + c) * 3];
            a[0] += k * p.rgb[0]; a[1] += k * p.rgb[1]; a[2] += k * p.rgb[2];
        }
    /* 符号和附加形状：旧表情的淡出、新表情的淡入 */
    float t = morph_t(e);
    if (e->morph_left_ms) add_pixels(acc, e->previous, 1.0f - t);
    add_pixels(acc, e->current, t);
    uint32_t sum = 0;
    for (int i = 0; i < FACE_GRID * FACE_GRID * 3; i++) {
        float v = acc[i] * e->brightness / 255.0f;
        if (v > 255) v = 255;
        out[i] = (uint8_t)(v + 0.5f);
        sum += out[i];
    }
    /* 功耗上限：总亮度超了就整体按比例调暗，保证电源不过载 */
    if (e->power_cap && sum > e->power_cap) {
        for (int i = 0; i < FACE_GRID * FACE_GRID * 3; i++)
            out[i] = (uint8_t)((uint32_t)out[i] * e->power_cap / sum);
    }
}
