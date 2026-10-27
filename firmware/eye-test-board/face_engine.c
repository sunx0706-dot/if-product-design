#include "face_engine.h"

#include <string.h>

/* 睁着眼的表情才眨眼；闭眼、笑眯眼、安全相关的样子不眨 */
static int blinkable(face_id_t id) {
    switch (id) {
    case FACE_CALM: case FACE_CURIOUS: case FACE_FOCUS: case FACE_LOOK_LEFT: case FACE_LOOK_UP:
    case FACE_LOOK_UP_LEFT: case FACE_SURPRISED: case FACE_WOW: case FACE_ANXIOUS:
    case FACE_CUTE: case FACE_LISTENING: case FACE_EXCLAIM: case FACE_THINKING:
        return 1;
    default:
        return 0;
    }
}

static uint32_t next_rand(face_engine_t *e) {   /* xorshift32 */
    uint32_t x = e->rng;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return e->rng = x;
}

static void schedule_blink(face_engine_t *e) {
    e->blink_in_ms = FACE_BLINK_MIN_MS + next_rand(e) % (FACE_BLINK_MAX_MS - FACE_BLINK_MIN_MS + 1);
}

void face_init(face_engine_t *e, uint32_t seed) {
    memset(e, 0, sizeof(*e));
    e->current = e->previous = FACE_CALM;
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

void face_set(face_engine_t *e, int id) {
    if (id < 0 || id >= FACE_COUNT || (face_id_t)id == e->current) return;
    e->previous = e->current;
    e->current = (face_id_t)id;
    e->blink_left_ms = 0;
    /* 安全相关的样子立刻出现，不渐变：一眼就要看到 */
    e->fade_left_ms = (FACE_DEFS[id].safety || FACE_DEFS[e->previous].safety) ? 0 : FACE_FADE_MS;
}

void face_set_talk(face_engine_t *e, uint8_t level) { e->talk_level = level; }

void face_tick(face_engine_t *e, uint32_t dt_ms) {
    e->fade_left_ms = dt_ms >= e->fade_left_ms ? 0 : e->fade_left_ms - dt_ms;
    if (e->blink_left_ms) {
        e->blink_left_ms = dt_ms >= e->blink_left_ms ? 0 : e->blink_left_ms - dt_ms;
        if (!e->blink_left_ms) schedule_blink(e);
        return;
    }
    if (dt_ms >= e->blink_in_ms) {
        if (blinkable(e->current) && !e->talk_level && !e->fade_left_ms) e->blink_left_ms = FACE_BLINK_MS;
        else schedule_blink(e);
    } else {
        e->blink_in_ms -= dt_ms;
    }
}

static face_id_t shown_for(const face_engine_t *e, face_id_t base) {
    if (FACE_DEFS[base].safety) return base;                 /* 安全样子不被说话、眨眼改掉 */
    if (e->talk_level) {
        if (e->talk_level < 85) return FACE_TALK_A;
        if (e->talk_level < 170) return FACE_TALK_B;
        return FACE_TALK_C;
    }
    if (e->blink_left_ms && blinkable(base)) return FACE_BLINK;
    return base;
}

face_id_t face_shown(const face_engine_t *e) { return shown_for(e, e->current); }

static void add_face(uint16_t acc[], face_id_t id, uint32_t weight /* 0–256 */) {
    const face_def_t *f = &FACE_DEFS[id];
    for (uint16_t i = 0; i < f->count; i++) {
        const face_pixel_t *p = &f->pixels[i];
        if (p->col >= FACE_GRID || p->row >= FACE_GRID) continue;
        uint16_t *c = &acc[(p->row * FACE_GRID + p->col) * 3];
        uint32_t k = p->level * weight;                       /* 0–65280 */
        c[0] += (uint16_t)((p->r * k) >> 16);
        c[1] += (uint16_t)((p->g * k) >> 16);
        c[2] += (uint16_t)((p->b * k) >> 16);
    }
}

void face_render(const face_engine_t *e, uint8_t out[FACE_GRID * FACE_GRID * 3]) {
    static uint16_t acc[FACE_GRID * FACE_GRID * 3];
    memset(acc, 0, sizeof(acc));
    face_id_t now = face_shown(e);
    if (e->fade_left_ms) {
        uint32_t w_old = (uint32_t)e->fade_left_ms * 256 / FACE_FADE_MS;
        add_face(acc, shown_for(e, e->previous), w_old);
        add_face(acc, now, 256 - w_old);
    } else {
        add_face(acc, now, 256);
    }
    uint32_t sum = 0;
    for (int i = 0; i < FACE_GRID * FACE_GRID * 3; i++) {
        uint32_t v = (uint32_t)acc[i] * e->brightness / 255;
        if (v > 255) v = 255;
        out[i] = (uint8_t)v;
        sum += v;
    }
    /* 功耗上限：总亮度超了就整体按比例调暗，保证电源不过载 */
    if (e->power_cap && sum > e->power_cap) {
        for (int i = 0; i < FACE_GRID * FACE_GRID * 3; i++)
            out[i] = (uint8_t)((uint32_t)out[i] * e->power_cap / sum);
    }
}
