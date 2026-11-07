#include "person_track.h"

#include <math.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

void pt_init(person_track_t *t, float hfov_deg, int width, int mirror) {
    memset(t, 0, sizeof(*t));
    t->tan_half = tanf(hfov_deg * 0.5f * (float)M_PI / 180.0f);
    t->width = width;
    t->mirror = mirror;
}

static float box_el(const person_track_t *t, const pt_box_t *b, int height) {
    if (height <= 0 || t->width <= 0) return 0;
    float half = height * 0.5f, face_y = b->y1 + 0.18f * (b->y2 - b->y1);
    float v = (half - face_y) / half;                       /* -1（画面最下）… 1（最上） */
    float tan_v = t->tan_half * height / t->width;          /* 方形像素：竖直视角按画面比例算 */
    return atanf(v * tan_v) * 180.0f / (float)M_PI;
}

static float box_az(const person_track_t *t, const pt_box_t *b) {
    float half = t->width * 0.5f;
    float u = ((b->x1 + b->x2) * 0.5f - half) / half;      /* -1（画面最左）… 1（最右） */
    if (t->mirror) u = -u;
    return atanf(u * t->tan_half) * 180.0f / (float)M_PI;
}

int pt_update(person_track_t *t, const pt_box_t *boxes, int n, int height, uint32_t now) {
    int was = t->present;
    const pt_box_t *pick = 0;
    float pick_az = 0, best = -1;
    for (int i = 0; i < n; i++) {
        const pt_box_t *b = &boxes[i];
        if (b->score < PT_MIN_SCORE) continue;
        float az = box_az(t, b);
        float key;
        if (t->hits > 0) {                                   /* 正在跟：离上一次最近的那个 */
            float d = fabsf(az - t->az);
            if (d > PT_SAME_DEG && t->present) continue;
            key = 1000.0f - d;
        } else {                                             /* 刚开始：最大的那个（离得最近） */
            key = (b->x2 - b->x1) * (b->y2 - b->y1);
        }
        if (key > best) {
            best = key;
            pick = b;
            pick_az = az;
        }
    }
    if (pick) {
        if (t->hits == 0 || now - t->last_hit > PT_CONFIRM_MS) {
            t->hits = 0;
            t->first_hit = now;
            t->az = pick_az;
            t->el = box_el(t, pick, height);
        }
        t->hits++;
        t->az += 0.5f * (pick_az - t->az);                   /* 平滑：每帧走一半 */
        t->el += 0.5f * (box_el(t, pick, height) - t->el);
        t->size = height > 0 ? (pick->y2 - pick->y1) / height : 0;
        t->last_hit = now;
        if (!t->present && t->hits >= PT_CONFIRM_HITS && now - t->first_hit <= PT_CONFIRM_MS) t->present = 1;
    } else if (t->hits > 0 && now - t->last_hit > PT_LOST_MS) {
        t->present = 0;
        t->hits = 0;
    }
    return t->present != was;
}
