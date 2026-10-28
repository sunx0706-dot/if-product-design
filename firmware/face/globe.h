/*
 * 伊芙的球面：把表情、氛围灯、音乐灯效画到整球 1800 颗灯珠上。
 *
 * 分三层，最后叠在一起：
 *   底层「整球灯效」：氛围灯（整球一种颜色慢慢呼吸 / 流动）或音乐（按纬度一圈圈往下流，跟着节拍亮）
 *   中间「窗口」：在正前方挖一块圆形的黑，把底层灯效让开
 *   上层「眼睛」：face_engine 画出的 32×32 表情，只投影到正前方、摄像头下面那一小块球面上（不是整个球）
 *
 * 平时（醒着、没放歌）：底层关掉，只有眼睛亮，球其他地方全黑（熏黑球壳看起来就是一个黑球）。
 * 放歌时叫它：底层继续流，前面的窗口慢慢张开变黑，眼睛用音乐此刻的颜色睁开；安全颜色（琥珀、粉红、静音红）
 *   不会被音乐借走，安全表情（确认、出错、静音）永远用自己的颜色。
 *
 * 用法：
 *   globe_t g; globe_init(&g, 种子);
 *   globe_set_mode(&g, GLOBE_MUSIC);           // 放歌
 *   每帧：globe_music_levels(&g, 8 段频谱); globe_tick(&g, 毫秒); globe_render(&g, 输出);
 *   被叫到：globe_wake(&g, 1); face_set(&g.face, face_find("listening"));
 * 输出按灯珠真实的串接顺序排：第 0 片 A 路、第 0 片 B 路、第 1 片 A 路……，每颗 3 字节 RGB。
 */
#ifndef EVE_GLOBE_H
#define EVE_GLOBE_H

#include <stdint.h>
#include "face_engine.h"
#include "globe_map.h"

#ifdef __cplusplus
extern "C" {
#endif

#define GLOBE_STRAND_LEN(s) ((s) % 2 == 0 ? GLOBE_LED_A : GLOBE_LED_B)   /* 第 s 路（0–5）有几颗 */
#define GLOBE_TOTAL (GLOBE_PIECES * (GLOBE_LED_A + GLOBE_LED_B))
#define GLOBE_BANDS 8                 /* 音乐频谱分几段（低音 → 高音） */

/* 表情和摄像头在同一面（正前方，第 0 片软板的竖脊上）：
 * 摄像头在「额头」，从球顶往下 35°；表情区域的中心在它下面 62°，区域半径 45°（约 24 颗灯宽）。
 * 球的其他地方从来不画表情。 */
#define GLOBE_CAMERA_POLAR_DEG 35.0f
#define GLOBE_FACE_POLAR_DEG 62.0f
#define GLOBE_FACE_HALF_DEG 45.0f
#define GLOBE_GRID_CU 15.5f           /* 表情网格里画了东西的部分（第 3–27 列、第 3–18 行）的中心，对准表情区域中心 */
#define GLOBE_GRID_CV 10.5f
#define GLOBE_GRID_SPAN 16.0f         /* 网格中心到区域边上（45°）有几格 */
#define GLOBE_WINDOW_MS 450           /* 放歌时被叫到，窗口张开的时间 */
#define GLOBE_MODE_FADE_MS 600        /* 底层灯效切换的渐变 */

/* 功耗：WS2812B-2020 每个颜色通道全亮约 12 mA（5 V）。下面是灯珠的「发光」功耗上限，不含灯珠芯片自身的静态电流 */
#define GLOBE_MA_PER_CHANNEL 12.0f
#define GLOBE_CAP_FACE_MW 3000        /* 只亮眼睛：3 W 足够 */
#define GLOBE_CAP_SCENE_MW 11000      /* 整球氛围灯 / 音乐：11 W（底座 5 V 预算里留给球的部分） */

typedef enum { GLOBE_FACE, GLOBE_AMBIENT, GLOBE_MUSIC } globe_mode_t;
typedef enum { AMBIENT_SOLID, AMBIENT_BREATHE, AMBIENT_AURORA } ambient_style_t;

typedef struct {
    float x, y, z;          /* 单位方向：x 朝右（面对伊芙看），y 朝上，z 朝前 */
    float polar;            /* 从球顶算起的极角（度） */
    float gu, gv;           /* 投影到表情网格的坐标（格），在眼睛区域外为 -1 */
    float front;            /* 和眼睛中心方向的夹角（度） */
} globe_led_info_t;

typedef struct {
    face_engine_t face;
    globe_mode_t mode, prev_mode;
    uint32_t mode_fade_ms;  /* 底层切换还剩多久 */
    uint8_t ambient_rgb[3];
    ambient_style_t ambient_style;
    float bands[GLOBE_BANDS];         /* 平滑后的频谱 0–1 */
    float beat;                       /* 节拍冲击，打一下跳到 1 再衰减 */
    float music_hue;                  /* 音乐此刻的主色（度） */
    int awake;                        /* 1 = 显示眼睛 */
    float window;                     /* 窗口张开程度 0–1 */
    float eyes;                       /* 眼睛亮度 0–1（醒来 / 睡去时渐变） */
    uint8_t brightness;               /* 用户设置的整体亮度 0–255 */
    uint32_t t_ms;
} globe_t;

extern globe_led_info_t GLOBE_LEDS[GLOBE_TOTAL];   /* globe_init 时算好，按输出顺序 */

void globe_init(globe_t *g, uint32_t seed);
void globe_set_mode(globe_t *g, globe_mode_t m);
void globe_set_ambient(globe_t *g, uint8_t r, uint8_t gg, uint8_t b, ambient_style_t style);
void globe_music_levels(globe_t *g, const uint8_t levels[GLOBE_BANDS]);   /* 每帧喂一次频谱 */
void globe_wake(globe_t *g, int on);        /* 显示 / 收起眼睛 */
void globe_tick(globe_t *g, uint32_t dt_ms);
void globe_render(globe_t *g, uint8_t out[GLOBE_TOTAL * 3]);
uint32_t globe_power_mw(const uint8_t out[GLOBE_TOTAL * 3]);   /* 估算这一帧灯珠发光功耗 */
float globe_eye_hue(float hue);             /* 音乐颜色 → 眼睛能用的颜色（避开安全颜色） */

#ifdef __cplusplus
}
#endif

#endif
