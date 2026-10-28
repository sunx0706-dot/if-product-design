/* 给 test_face_js.mjs 用：按固定剧本跑 C 版表情引擎，把每一步的 32×32 网格打印出来，网页版要算出一样的结果。 */
#include <stdio.h>
#include "face_engine.h"

static uint8_t buf[FACE_GRID * FACE_GRID * 3];

static void dump(face_engine_t *e, const char *tag) {
    face_render(e, buf);
    printf("%s", tag);
    for (int i = 0; i < FACE_GRID * FACE_GRID * 3; i++) printf(" %d", buf[i]);
    printf("\n");
}

int main(void) {
    face_engine_t e;
    char tag[64];
    for (int id = 0; id < FACE_COUNT; id++) {           /* 每个表情停稳 */
        face_init(&e, 1);
        e.blink_in_ms = 100000;
        face_set(&e, id);
        for (int i = 0; i < 40; i++) face_tick(&e, 10);
        snprintf(tag, sizeof(tag), "face %s", face_name((face_id_t)id));
        dump(&e, tag);
    }
    /* 变形、说话、眨眼、看人的半路 */
    face_init(&e, 1);
    e.blink_in_ms = 100000;
    face_set(&e, FACE_HAPPY);
    for (int i = 0; i < 14; i++) face_tick(&e, 10);
    dump(&e, "morph_calm_happy");
    face_set(&e, FACE_LOVE);
    for (int i = 0; i < 10; i++) face_tick(&e, 10);
    dump(&e, "morph_happy_love");
    for (int i = 0; i < 30; i++) face_tick(&e, 10);
    face_set(&e, FACE_CALM);
    for (int i = 0; i < 30; i++) face_tick(&e, 10);
    face_set_talk(&e, 200);
    for (int i = 0; i < 12; i++) face_tick(&e, 10);
    dump(&e, "talk");
    face_set_talk(&e, 0);
    for (int i = 0; i < 100; i++) face_tick(&e, 10);
    face_set_gaze(&e, -2, 1);
    for (int i = 0; i < 9; i++) face_tick(&e, 10);
    dump(&e, "gaze");
    face_set(&e, FACE_KISS);
    face_set_talk(&e, 230);
    for (int i = 0; i < 40; i++) face_tick(&e, 10);
    dump(&e, "kiss_talk");
    face_set_talk(&e, 0);
    face_set(&e, FACE_CALM);
    for (int i = 0; i < 100; i++) face_tick(&e, 10);
    e.blink_in_ms = 5;
    face_tick(&e, 10);
    face_tick(&e, 50);
    dump(&e, "blink");
    return 0;
}
