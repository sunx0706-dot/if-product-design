/* 在电脑上测试表情引擎：make test。顺便把每个表情画成图片，放在 preview 文件夹。 */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "face_engine.h"
#include "face_ref.h"

static uint8_t buf[FACE_GRID * FACE_GRID * 3];

static uint32_t total(const uint8_t *b) {
    uint32_t s = 0;
    for (int i = 0; i < FACE_GRID * FACE_GRID * 3; i++) s += b[i];
    return s;
}

static int lit_rows(const uint8_t *b, int r0, int r1) {     /* 第 r0–r1 行有几格亮 */
    int n = 0;
    for (int r = r0; r <= r1; r++)
        for (int c = 0; c < FACE_GRID; c++) {
            const uint8_t *p = &b[(r * FACE_GRID + c) * 3];
            n += (p[0] | p[1] | p[2]) != 0;
        }
    return n;
}

static void save_ppm(const char *path) {     /* 每格放大成 12×12，方便看 */
    FILE *f = fopen(path, "wb");
    if (!f) return;
    const int s = 12;
    fprintf(f, "P6 %d %d 255\n", FACE_GRID * s, FACE_GRID * s);
    for (int y = 0; y < FACE_GRID * s; y++)
        for (int x = 0; x < FACE_GRID * s; x++) {
            int edge = (x % s) >= s - 2 || (y % s) >= s - 2;
            uint8_t *p = &buf[((y / s) * FACE_GRID + x / s) * 3];
            uint8_t px[3] = {edge ? 0 : p[0], edge ? 0 : p[1], edge ? 0 : p[2]};
            fwrite(px, 1, 3, f);
        }
    fclose(f);
}

/* 让表情停稳（变形做完、不眨眼、不说话），画出来 */
static void settle(face_engine_t *e, int id) {
    face_set(e, id);
    e->blink_in_ms = 100000;
    e->blink_left_ms = 0;
    for (int i = 0; i < 40; i++) face_tick(e, 10);
    face_render(e, buf);
}

int main(void) {
    face_engine_t e;
    face_init(&e, 42);

    /* 1. 表情名能找到；不认识的名字被忽略 */
    assert(face_find("calm") == FACE_CALM && face_find("nope") == -1);
    face_set(&e, face_find("nope"));
    assert(e.current == FACE_CALM);

    /* 2. 每个表情停稳后，和设计工具（tools/glow_faces.py）算出来的一格不差（允许 ±2 的取整误差） */
    for (int id = 0; id < FACE_COUNT; id++) {
        face_init(&e, 1);
        settle(&e, id);
        static uint8_t ref[FACE_GRID * FACE_GRID * 3];
        memset(ref, 0, sizeof(ref));
        for (int i = 0; i < FACE_REF[id].count; i++) {
            const face_ref_px_t *p = &FACE_REF[id].px[i];
            uint8_t *q = &ref[(p->row * FACE_GRID + p->col) * 3];
            q[0] = p->r; q[1] = p->g; q[2] = p->b;
        }
        for (int i = 0; i < FACE_GRID * FACE_GRID * 3; i++)
            if (abs((int)buf[i] - (int)ref[i]) > 2) {
                printf("%s：第 %d 格不一样（%d / %d）\n", face_name((face_id_t)id), i / 3, buf[i], ref[i]);
                assert(0);
            }
        char path[64];
        snprintf(path, sizeof(path), "preview/%s.ppm", face_name((face_id_t)id));
        save_ppm(path);
    }

    /* 3. 变形是连续的：平静 → 开心 / 看左边 / 爱心，每 10 ms 一帧，相邻两帧每一格的变化都很小，不会跳 */
    const int pairs[][2] = {{FACE_CALM, FACE_HAPPY}, {FACE_CALM, FACE_LOOK_LEFT}, {FACE_HAPPY, FACE_SAD}, {FACE_CALM, FACE_LOVE},
                            {FACE_SURPRISED, FACE_SLEEPY}};
    for (unsigned k = 0; k < sizeof(pairs) / sizeof(pairs[0]); k++) {
        face_init(&e, 1);
        settle(&e, pairs[k][0]);
        uint8_t prev[sizeof(buf)];
        memcpy(prev, buf, sizeof(buf));
        uint32_t start = total(buf);
        face_set(&e, pairs[k][1]);
        e.blink_in_ms = 100000;
        int worst = 0, changed_mid = 0;
        for (int t = 0; t <= FACE_MORPH_MS; t += 10) {
            face_tick(&e, 10);
            face_render(&e, buf);
            for (int i = 0; i < (int)sizeof(buf); i++) {
                int d = abs((int)buf[i] - (int)prev[i]);
                if (d > worst) worst = d;
            }
            if (t == FACE_MORPH_MS / 2 && total(buf) != start) changed_mid = 1;
            memcpy(prev, buf, sizeof(buf));
        }
        printf("变形 %s → %s：相邻两帧单格最大变化 %d\n", face_name(pairs[k][0]), face_name(pairs[k][1]), worst);
        assert(changed_mid);
        assert(worst < 140);
    }

    /* 4. 变到一半又换：从半路开始变，不会先跳回去 */
    face_init(&e, 1);
    settle(&e, FACE_CALM);
    face_set(&e, FACE_SURPRISED);
    for (int i = 0; i < 14; i++) face_tick(&e, 10);
    face_pose_t half, after;
    face_pose(&e, &half);
    face_set(&e, FACE_SAD);
    face_pose(&e, &after);
    assert(half.l.ry == after.l.ry && half.l.cy == after.l.cy);

    /* 5. 眨眼：6 秒内一定会眨，眨的时候眼睛变扁，眨完恢复 */
    face_init(&e, 42);
    settle(&e, FACE_CALM);
    face_render(&e, buf);
    uint32_t open_sum = total(buf);
    e.blink_in_ms = 3000;
    int blinked = 0;
    for (int t = 0; t < 6000; t += 10) {
        face_tick(&e, 10);
        if (face_is_blinking(&e)) { blinked = 1; break; }
    }
    assert(blinked);
    face_tick(&e, 60);
    face_render(&e, buf);
    assert(total(buf) < open_sum / 2);
    face_tick(&e, FACE_BLINK_MS);
    face_render(&e, buf);
    assert(total(buf) == open_sum);

    /* 6. 说话：眼睛抬高，下面出现随音量张合的嘴；不说了嘴收起来、眼睛回去 */
    face_init(&e, 1);
    settle(&e, FACE_CALM);
    assert(lit_rows(buf, 16, 18) == 0);
    face_set_talk(&e, 220);
    for (int i = 0; i < 40; i++) face_tick(&e, 10);
    e.blink_left_ms = 0;
    face_render(&e, buf);
    int mouth_loud = lit_rows(buf, 16, 18);
    assert(mouth_loud > 0);
    face_set_talk(&e, 60);
    for (int i = 0; i < 20; i++) face_tick(&e, 10);
    e.blink_left_ms = 0;
    face_render(&e, buf);
    assert(lit_rows(buf, 16, 18) < mouth_loud);
    face_set_talk(&e, 0);
    for (int i = 0; i < 300; i++) face_tick(&e, 10);
    e.blink_left_ms = 0;
    face_render(&e, buf);
    assert(lit_rows(buf, 16, 18) == 0);

    /* 6b. 自己有嘴的表情（亲亲的嘟嘴）说话时，就是这张嘴跟着音量动，不会另外冒出一张嘴 */
    face_init(&e, 1);
    settle(&e, FACE_KISS);
    int pucker_still = lit_rows(buf, 15, 18);
    assert(pucker_still > 0);
    face_set_talk(&e, 255);
    for (int i = 0; i < 40; i++) face_tick(&e, 10);
    e.blink_left_ms = 0;
    face_render(&e, buf);
    assert(lit_rows(buf, 15, 19) > pucker_still);           /* 嘟嘴张大了 */
    assert(lit_rows(buf, 15, 19) <= pucker_still + 4);      /* 但还是那一张小嘴 */

    /* 7. 安全状态立刻出现（不变形、不眨眼），颜色固定 */
    face_init(&e, 1);
    face_set(&e, FACE_CONFIRM);
    assert(e.morph_left_ms == 0 && face_is_safety(&e));
    face_render(&e, buf);
    int amber = 0;
    for (int i = 0; i < FACE_GRID * FACE_GRID; i++)
        if (buf[i * 3] == 255 && buf[i * 3 + 1] == 194 && buf[i * 3 + 2] == 51) amber++;   /* 完全盖住的格子正好是琥珀色 */
    assert(amber >= 8);
    for (int t = 0; t < 8000; t += 10) { face_tick(&e, 10); assert(!face_is_blinking(&e)); }

    /* 8. 看人：眼睛整体平滑挪过去 */
    face_init(&e, 1);
    settle(&e, FACE_CALM);
    face_set_gaze(&e, -9, 0);                       /* 超出范围的被限制在 3 格 */
    face_tick(&e, 30);
    face_pose_t g;
    face_pose(&e, &g);
    assert(g.l.cx < FACE_DEFS[FACE_CALM].l.cx && g.l.cx > FACE_DEFS[FACE_CALM].l.cx - FACE_GAZE_MAX);
    for (int i = 0; i < 100; i++) face_tick(&e, 10);
    face_pose(&e, &g);
    assert(g.l.cx < FACE_DEFS[FACE_CALM].l.cx - FACE_GAZE_MAX + 0.05f);
    /* 8b. 上下：往上最多 3.5 格（约 13°），往下最多 2.5 格；球只能左右转，抬头全靠眼睛 */
    face_set_gaze(&e, 0, -9);
    for (int i = 0; i < 100; i++) face_tick(&e, 10);
    face_pose(&e, &g);
    assert(fabsf(g.l.cy - (FACE_DEFS[FACE_CALM].l.cy - FACE_GAZE_UP_MAX)) < 0.05f && fabsf(g.l.cx - FACE_DEFS[FACE_CALM].l.cx) < 0.05f);
    face_set_gaze(&e, 0, 9);
    for (int i = 0; i < 100; i++) face_tick(&e, 10);
    face_pose(&e, &g);
    assert(fabsf(g.l.cy - (FACE_DEFS[FACE_CALM].l.cy + FACE_GAZE_DOWN_MAX)) < 0.05f);

    /* 9. 亮度和功耗上限 */
    face_init(&e, 1);
    settle(&e, FACE_CALM);
    uint32_t full = total(buf);
    e.brightness = 128;
    face_render(&e, buf);
    assert(total(buf) < full * 6 / 10);
    e.brightness = 255;
    e.power_cap = 2000;
    face_render(&e, buf);
    assert(total(buf) <= 2000);

    printf("全部通过：%d 个表情\n", FACE_COUNT);
    return 0;
}
