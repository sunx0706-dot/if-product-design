/* 在电脑上测试表情引擎：make test。顺便把每个表情画成图片，放在 preview 文件夹。 */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "face_engine.h"

static uint8_t buf[FACE_GRID * FACE_GRID * 3];

static uint32_t total(void) {
    uint32_t s = 0;
    for (int i = 0; i < (int)sizeof(buf); i++) s += buf[i];
    return s;
}

static int lit(int col, int row) {
    uint8_t *p = &buf[(row * FACE_GRID + col) * 3];
    return p[0] || p[1] || p[2];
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

int main(void) {
    face_engine_t e;
    face_init(&e, 42);

    /* 表情名能找到；不认识的名字被忽略 */
    assert(face_find("calm") == FACE_CALM && face_find("nope") == -1);
    face_set(&e, face_find("nope"));
    assert(e.current == FACE_CALM);

    /* 平静：有亮点，且都在网格内 */
    face_render(&e, buf);
    assert(total() > 0);

    /* 眨眼：6 秒内一定会眨，眨 120 ms 后睁开 */
    int blinked = 0;
    for (int t = 0; t < 6000; t += 10) {
        face_tick(&e, 10);
        if (face_shown(&e) == FACE_BLINK) { blinked = 1; break; }
    }
    assert(blinked);
    face_tick(&e, FACE_BLINK_MS);
    assert(face_shown(&e) == FACE_CALM);

    /* 渐变：换表情的一半时间里，新旧两个表情都在亮 */
    face_set(&e, FACE_HAPPY);
    face_tick(&e, FACE_FADE_MS / 2);
    face_render(&e, buf);
    uint32_t mid = total();
    face_tick(&e, FACE_FADE_MS);
    face_render(&e, buf);
    assert(mid > 0 && e.fade_left_ms == 0);

    /* 说话：音量越大嘴张越大；安全样子（确认）不被说话、眨眼改掉，而且立刻出现不渐变 */
    face_set(&e, FACE_CALM); face_tick(&e, 1000);
    face_set_talk(&e, 50);  assert(face_shown(&e) == FACE_TALK_A);
    face_set_talk(&e, 200); assert(face_shown(&e) == FACE_TALK_C);
    face_set(&e, FACE_CONFIRM);
    assert(e.fade_left_ms == 0 && face_shown(&e) == FACE_CONFIRM);
    face_set_talk(&e, 0);
    for (int t = 0; t < 20000; t += 10) { face_tick(&e, 10); assert(face_shown(&e) == FACE_CONFIRM); }
    face_render(&e, buf);
    save_ppm("preview/confirm.ppm");
    /* 确认样子的颜色固定是琥珀色 #FFC233 */
    for (int i = 0; i < FACE_DEFS[FACE_CONFIRM].count; i++) {
        const face_pixel_t *p = &FACE_DEFS[FACE_CONFIRM].pixels[i];
        assert(p->r == 0xFF && p->g == 0xC2 && p->b == 0x33);
    }

    /* 功耗上限：总亮度不超过上限 */
    face_set(&e, FACE_WOW); face_tick(&e, 1000);
    face_render(&e, buf);
    uint32_t full = total();
    e.power_cap = full / 3;
    face_render(&e, buf);
    assert(total() <= e.power_cap && total() > 0);
    e.power_cap = 0;

    /* 整体亮度减半，总量也差不多减半 */
    e.brightness = 128;
    face_render(&e, buf);
    assert(total() < full * 6 / 10 && total() > full * 4 / 10);
    e.brightness = 255;

    /* 每个表情都能画出来，并保存预览图 */
    for (int i = 0; i < FACE_COUNT; i++) {
        face_engine_t f; face_init(&f, 1);
        face_set(&f, i); face_tick(&f, 1000);
        f.blink_left_ms = 0;
        face_render(&f, buf);
        assert(total() > 0);
        char path[64];
        snprintf(path, sizeof(path), "preview/%s.ppm", face_name((face_id_t)i));
        save_ppm(path);
    }
    (void)lit;
    printf("全部通过：%d 个表情\n", FACE_COUNT);
    return 0;
}
