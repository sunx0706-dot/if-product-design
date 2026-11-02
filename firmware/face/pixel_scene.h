/*
 * 伊芙「画给你看」：一句话生成的小像素动画（「给我一个 3 分钟的沙漏」「画个下雨的样子」）。
 *
 * 大脑（brain/eve/pixels.py）把画面拼成几十到几百字节的「画面描述」发给设备，设备每帧按时间算出每一格的颜色：
 *   沙漏的沙子按真实时间漏完、倒计时数字一秒一秒走、雨一直下……断网了也照样走完。
 * 同一份描述在球上画成 32×32（正前方，一格 = 一颗灯，和表情一样大），在挂坠上画成 17×17。
 * 坐标都是 0–1 的比例（0 = 左 / 上，1 = 右 / 下），所以两边画出来是同一个样子。
 *
 * 只算颜色，不碰硬件，可以在电脑上测试（make test，和 brain/eve/pixels.py 的画法逐格对比）。
 *
 * 描述的格式（小端）：
 *   头 9 字节：'P'、版本 1、flags（bit0 = 放完叮一声）、底色 R G B、时长秒数（2 字节）、元素个数
 *   每个元素：种类、R G B、动画、动画周期（2 字节，单位 10 ms）、动画位移 dx dy（有符号，单位 1/100 画面）、参数个数、参数……
 *   参数都是 0–250 的字节：坐标、大小 = 值 / 250。
 */
#ifndef EVE_PIXEL_SCENE_H
#define EVE_PIXEL_SCENE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define PXS_MAX_BYTES 1024
#define PXS_MAX_ITEMS 24
#define PXS_MAX_PARAMS 12
#define PXS_MAX_PARTICLES 48
#define PXS_FADE_MS 500               /* 开始、结束时淡入淡出 */

typedef enum {
    PXS_RECT = 1, PXS_CIRCLE, PXS_RING, PXS_LINE, PXS_TRI,
    PXS_FILL,                         /* 随时间填满 / 漏空的方块：x y w h 朝向 起始量 结束量 */
    PXS_PARTICLES,                    /* 粒子：种类 个数 x y w h（范围） */
    PXS_COUNTDOWN,                    /* 剩余时间 分:秒：x y（左上角） */
    PXS_TEXT,                         /* 几个字符（数字、大写字母、少量符号）：x y 字符… */
} pxs_kind_t;

typedef enum { PXS_RAIN, PXS_SNOW, PXS_STARS, PXS_BUBBLES, PXS_CONFETTI, PXS_FIRE, PXS_SPARKLE, PXS_FIREWORKS, PXS_PARTICLE_KINDS } pxs_particle_t;
typedef enum { PXS_ANIM_NONE, PXS_ANIM_BLINK, PXS_ANIM_PULSE, PXS_ANIM_BOUNCE, PXS_ANIM_SLIDE, PXS_ANIM_SPIN, PXS_ANIM_FADE_IN, PXS_ANIMS } pxs_anim_t;

typedef struct {
    uint8_t kind, rgb[3], anim, np;
    uint16_t period_ms;
    float dx, dy;
    uint8_t p[PXS_MAX_PARAMS];
} pxs_item_t;

typedef struct {
    int active;
    uint8_t flags, bg[3], n;
    uint32_t seconds;
    pxs_item_t items[PXS_MAX_ITEMS];
    uint32_t t_ms;                    /* 开始以后过了多久 */
} pxs_t;

/* 读一份描述：成功返回 0；格式不对返回 -1（原来的画面不变） */
int pxs_load(pxs_t *s, const uint8_t *data, int len);
void pxs_stop(pxs_t *s);
void pxs_tick(pxs_t *s, uint32_t dt_ms);
int pxs_done(const pxs_t *s);                     /* 时长到了（还没 stop） */
float pxs_alpha(const pxs_t *s);                  /* 淡入淡出：0–1 */
/* 画成 n×n（17 或 32），每格 RGB 0–255（人眼亮度，还没做 gamma） */
void pxs_render(const pxs_t *s, int n, uint8_t *out);

#ifdef __cplusplus
}
#endif

#endif
