/*
 * 伊芙的眼睛：表情引擎。
 *
 * 每只眼睛不是一张图，而是一组参数（位置、大小、圆角、眼皮、月牙切口、高光…，见 face_data.h）。
 * 换表情时，参数在 FACE_MORPH_MS 里从旧表情平滑地变到新表情（先快后慢），所以眼睛是连续变形、移动的：
 *   平静 → 开心：眼睛下半边慢慢被切成月牙；看左边：眼睛滑过去；惊讶：眼睛一下睁大。
 * 爱心、星星这类符号：眼睛缩成一个点的同时符号淡入。
 * 眨眼：上下眼皮合上再张开（不是换一张图）。说话：眼睛稍微抬高，下面的嘴随音量连续张合。
 * 看人：face_set_gaze 让两只眼睛整体往那边挪，也是平滑过去的。
 * 安全状态（等确认、出错、静音）不变形、不眨眼，立刻出现，颜色固定。
 *
 * 只算 32×32 网格每一格的颜色，不碰硬件，可以在电脑上测试。球面上怎么摆见 globe.c。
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
#endif

#define FACE_MORPH_MS 180       /* 两个表情之间变形的时长 */
#define FACE_BLINK_MS 170       /* 一次眨眼：合上 70 ms，张开 100 ms */
#define FACE_BLINK_MIN_MS 2500  /* 两次眨眼的最短间隔 */
#define FACE_BLINK_MAX_MS 6000  /* 两次眨眼的最长间隔 */
#define FACE_TALK_LIFT 2.2f     /* 说话时眼睛抬高几格，给嘴腾位置 */
#define FACE_GAZE_MAX 3.0f      /* 看人时眼睛左右最多挪几格（再偏就让电机转身） */
#define FACE_GAZE_UP_MAX 3.5f   /* 往上最多挪几格（一格一圈灯约 3.77°，3.5 格约 13°）：球只能左右转，抬头全靠眼睛在球面上往上看 */
#define FACE_GAZE_DOWN_MAX 2.5f /* 往下最多挪几格 */

typedef struct {
    face_eye_t l, r;
    face_mouth_t m;
    float rgb[3];
} face_pose_t;

typedef struct {
    face_id_t current, previous;
    face_pose_t from;           /* 这次变形开始时的样子（可能是上一次变形的半路） */
    uint32_t morph_left_ms;     /* 变形还剩多久，0 = 没在变 */
    uint32_t blink_in_ms;       /* 离下一次眨眼还有多久 */
    uint32_t blink_left_ms;     /* 正在眨眼时还剩多久 */
    uint8_t talk_level;         /* 说话音量 0–255，0 = 没在说话 */
    float talk_open;            /* 嘴张开程度 0–1（跟着音量，平滑过） */
    float talking;              /* 0–1：在说话的程度（眼睛抬高、嘴出现），平滑过 */
    float gaze_x, gaze_y;       /* 想看的方向（格） */
    float look_x, look_y;       /* 眼睛现在实际挪了多少（平滑地追 gaze） */
    uint8_t brightness;         /* 整体亮度 0–255 */
    uint32_t power_cap;         /* 所有通道数值之和的上限（近似灯珠总电流），0 = 不限 */
    uint32_t rng;
} face_engine_t;

void face_init(face_engine_t *e, uint32_t seed);
int face_find(const char *name);                      /* 表情名 → 编号，找不到返回 -1 */
const char *face_name(face_id_t id);
void face_set(face_engine_t *e, int id);              /* id < 0 时忽略 */
void face_set_talk(face_engine_t *e, uint8_t level);
void face_set_gaze(face_engine_t *e, float dx, float dy);   /* 往右 / 往下看多少格（左右限制在 ±FACE_GAZE_MAX，上下在 -FACE_GAZE_UP_MAX…FACE_GAZE_DOWN_MAX） */
void face_tick(face_engine_t *e, uint32_t dt_ms);
int face_is_safety(const face_engine_t *e);           /* 现在是不是安全状态（等确认、出错、静音） */
int face_is_blinking(const face_engine_t *e);
void face_pose(const face_engine_t *e, face_pose_t *out);   /* 此刻真正显示的样子（变形、眨眼、说话、看人都算进去） */
void face_render(const face_engine_t *e, uint8_t out[FACE_GRID * FACE_GRID * 3]);

#ifdef __cplusplus
}
#endif

#endif
