/*
 * 伊芙的眼睛：表情引擎。
 *
 * 只做一件事：根据当前表情、眨眼、说话、渐变，算出 32×32 像素网格每一格的颜色。
 * 不碰任何硬件，所以可以在电脑上测试；网格到球面上约 2000 颗灯珠的对应表，等灯板定了再加。
 *
 * 用法：
 *   face_engine_t e; face_init(&e, 种子);
 *   face_set(&e, face_find("happy"));     // 大脑返回的表情名
 *   每帧：face_tick(&e, 距上一帧的毫秒); face_render(&e, rgb缓冲区);
 */
#ifndef EVE_FACE_ENGINE_H
#define EVE_FACE_ENGINE_H

#include <stdint.h>
#include "face_data.h"

#ifdef __cplusplus
extern "C" {
#ifdef __cplusplus
}
#endif

#endif

#define FACE_FADE_MS 150        /* 两个表情之间的渐变时长 */
#define FACE_BLINK_MS 120       /* 一次眨眼的时长 */
#define FACE_BLINK_MIN_MS 2500  /* 两次眨眼的最短间隔 */
#define FACE_BLINK_MAX_MS 6000  /* 两次眨眼的最长间隔 */

typedef struct {
    face_id_t current, previous;
    uint32_t fade_left_ms;      /* 渐变还剩多久，0 = 没在渐变 */
    uint32_t blink_in_ms;       /* 离下一次眨眼还有多久 */
    uint32_t blink_left_ms;     /* 正在眨眼时还剩多久 */
    uint8_t talk_level;         /* 说话音量 0–255，0 = 没在说话 */
    uint8_t brightness;         /* 整体亮度 0–255 */
    uint32_t power_cap;         /* 所有通道数值之和的上限（近似灯珠总电流），0 = 不限 */
    uint32_t rng;
} face_engine_t;

void face_init(face_engine_t *e, uint32_t seed);
int face_find(const char *name);                      /* 表情名 → 编号，找不到返回 -1 */
const char *face_name(face_id_t id);
void face_set(face_engine_t *e, int id);              /* id < 0 时忽略 */
void face_set_talk(face_engine_t *e, uint8_t level);
void face_tick(face_engine_t *e, uint32_t dt_ms);
face_id_t face_shown(const face_engine_t *e);         /* 此刻真正显示的表情（考虑眨眼、说话） */
void face_render(const face_engine_t *e, uint8_t out[FACE_GRID * FACE_GRID * 3]);

#ifdef __cplusplus
}
#endif

#endif
