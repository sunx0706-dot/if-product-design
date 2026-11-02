/*
 * 伊芙的球面：把表情、氛围灯、音乐灯效画到整球 1830 颗灯珠上。
 *
 * 分三层，最后叠在一起：
 *   底层「整球灯效」：氛围灯（整球一种颜色慢慢呼吸 / 流动）或音乐（按纬度一圈圈往下流，跟着节拍亮）
 *   中间「窗口」：在正前方挖一块圆形的黑，把底层灯效让开
 *   上层「眼睛」：face_engine 画出的 32×32 表情，只投影到正前方那一面（大眼睛，一格 ≈ 一颗灯），背面和顶上从来不画
 *
 * 平时（醒着、没放歌）：底层关掉，只有眼睛亮，球其他地方全黑（熏黑球壳看起来就是一个黑球）。
 * 放歌时叫它：底层继续流，前面的窗口慢慢张开变黑，眼睛用音乐此刻的颜色睁开；安全颜色（琥珀、粉红、静音红）
 *   不会被音乐借走，安全表情（确认、出错、静音）永远用自己的颜色。
 *
 * 放歌还有一种「封面」样子（GLOBE_COVER）：整球是这张专辑封面的颜色化成的一片海，慢慢流动起伏；
 *   专辑封面浮在这片海上，慢慢绕着球转，边上的颜色往外化开、融进海里（换歌时封面和海一起渐变成新的）。
 *   整球只有 11 W：背对人的那半边暗到 15%，电留给看得见的正面。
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
#include "pixel_scene.h"

#ifdef __cplusplus
extern "C" {
#endif

#define GLOBE_STRAND_LEN(s) ((s) % 2 == 0 ? GLOBE_LED_A : GLOBE_LED_B)   /* 第 s 路（0–5）有几颗 */
#define GLOBE_TOTAL (GLOBE_PIECES * (GLOBE_LED_A + GLOBE_LED_B))
#define GLOBE_BANDS 8                 /* 音乐频谱分几段（低音 → 高音） */

/* 正前方 = 第 0 片和第 1 片软板之间的接缝（方位角 0°）。
 * 表情：网格一格 = 一颗灯，不拉伸、不重新采样。第 17 圈到碗沿每圈都是 96 颗、上下一列一列对齐，
 *   所以表情网格第 r 行就是第 r + 9 圈，第 c 列就是从正前方往右数第 c − 15.5 列（每列 3.75°）。
 *   表情数据里边角那些「只盖住一部分」的格子亮度低，眼睛的圆角就是这么出来的——和效果图一模一样。
 *   眼睛（网格第 8–16 行）落在第 17–25 圈，中心在第 21 圈（球顶往下约 79°）；区域外（侧后方、顶上）从来不画表情。
 * 摄像头藏在球壳里面、两只眼睛正中间：软板在接缝、第 20 和第 21 圈之间的角上切出一个约 2.4 mm 的孔，
 *   摄像头从这个孔透过熏黑球壳往外看，外面看不见。这里一颗灯也没有，所以不会挡住表情。 */
#define GLOBE_FRONT_AZ_DEG 60.0f      /* 软板坐标里正前方的方位角（第 0 片竖脊 +60° = 和第 1 片的接缝） */
#define GLOBE_CAMERA_POLAR_DEG (20.5f * GLOBE_ROW_DEG)
#define GLOBE_GRID_ROW0 9             /* 表情网格第 0 行 = 第 9 圈 */
#define GLOBE_GRID_COL_DEG 3.75f      /* 一列 = 360° / 96 */
#define GLOBE_FACE_POLAR_DEG ((12.0f + GLOBE_GRID_ROW0) * GLOBE_ROW_DEG)   /* 表情区域中心（两只眼睛的中心高度） */
#define GLOBE_FACE_HALF_DEG 70.0f
#define GLOBE_WINDOW_MS 450           /* 放歌时被叫到，窗口张开的时间 */
#define GLOBE_MODE_FADE_MS 600        /* 底层灯效切换的渐变 */

/* 专辑封面 */
#define GLOBE_COVER_N 24              /* 封面缩成 24×24 喂进来（大脑那边缩好） */
#define GLOBE_COVER_POLAR_DEG 58.0f   /* 封面中心的高度（从球顶算的极角）：正前方眼睛那一带 */
#define GLOBE_COVER_HALF_DEG 40.0f    /* 封面半边多大（度）：约 21 × 21 颗灯，正面看差不多半个球 */
#define GLOBE_SEA_K 0.95f             /* 海的亮度 */
#define GLOBE_MELT_DEG 22.0f          /* 封面边上的颜色往外化开多远（度） */

/* 头盔（所有款式共用一个开口，model/sphere_skins/README.md）：整个球包住，只在正面开一个「脸」的窗口；
 * 下沿在极角 97.5°（碗沿上面约 1 cm，转身不碰），下沿和碗沿之间露出一圈灯（下面叫「裙边」）。
 * 发箍：跨过球顶的一条窄带（x-y 平面里，左右各到 46°）。 */
#define GLOBE_HELMET_WIN_AZ 50.0f     /* 窗口左右各多宽（度）：眼睛最外边在 ±41° */
#define GLOBE_HELMET_WIN_TOP 30.0f    /* 窗口上沿（极角，度）：表情网格从 34° 开始 */
#define GLOBE_HELMET_EDGE 97.5f       /* 头盔下沿（极角，度）：第 25 圈（歌词最下面一行）还在窗口里 */
#define GLOBE_ACC_MARGIN 1.5f         /* 边上被盖住一半的灯也算盖住 */
/* 戴着头盔放歌时，脸的窗口分上下两块：上面是封面（第 8–17 圈），下面 8 行是歌词（第 18–25 圈，一列一列对齐）。
 * 歌词由大脑画好（brain/eve/music.py 的 lyric_bitmap：每句一张 8 点高的点阵（缝合像素 8 px），每列 2 字节）；没有歌词时下面是跳动的柱子。 */
#define GLOBE_LYRIC_ROW0 18           /* 歌词最上面一行在第几圈 */
#define GLOBE_LYRIC_H 8
#define GLOBE_LYRIC_LINES 96
#define GLOBE_LYRIC_COLS 4000
#define GLOBE_COVER_WIN_BOTTOM ((GLOBE_LYRIC_ROW0 - 0.5f) * GLOBE_ROW_DEG)   /* 封面那块的下沿（极角） */
#define GLOBE_BAND_DEG 46.0f
#define GLOBE_BAND_HALF_W 0.12f       /* 发箍半宽（单位球上的 |z|，约 ±7°） */
#define GLOBE_COVER_TURN_S 48.0f      /* 绕球一圈多少秒 */
#define GLOBE_COVER_SWAP_MS 1500      /* 换歌时封面渐变 */
#define GLOBE_SEA_N 4                 /* 「颜色的海」用封面切成 4×4 块的平均色铺成 */
/* 开机动画（一共 6.5 秒）：先黑一下 → 碗沿一个光点绕一圈（底座那边画）→ 光从碗沿「倒」进球里，一圈圈往上流、
 * 往正前方收拢 → 在两眼中间聚成一个小光点，呼吸一下 → 眼睛从中线慢慢睁开一半、停一下（像刚睡醒），再完全睁开
 * → 眨一下，左右看看，看向你 */
#define GLOBE_BOOT_MS 6500
#define GLOBE_BOOT_POUR_MS 1200       /* 光开始流进球里 */
#define GLOBE_BOOT_DOT_MS 2400        /* 聚成光点 */
#define GLOBE_BOOT_OPEN_MS 3000       /* 开始睁眼 */
/* 关机动画（3.2 秒，开机倒过来放）：眼睛慢慢闭成一条线 → 收成一个光点 → 光往下沉、散开回到碗沿 → 全黑。
 * 只有关机才全黑；平时休息（没人、没说话）是闭着眼睛的暗暗的呼吸光 */
#define GLOBE_SHUTDOWN_MS 3200

/* 功耗：WS2812B-2020 每个颜色通道全亮约 12 mA（5 V）。下面是灯珠的「发光」功耗上限，不含灯珠芯片自身的静态电流 */
#define GLOBE_MA_PER_CHANNEL 12.0f
#define GLOBE_CAP_FACE_MW 3000        /* 只亮眼睛：3 W 足够 */
#define GLOBE_CAP_STANDBY_MW 3500      /* 待机（时钟 + 天气）：一直亮着，3.5 W 封顶 */
#define GLOBE_CAP_SCENE_MW 13000      /* 整球氛围灯 / 音乐最多 13 W：球里所有电都过滑环（2 路 × 2 A ≈ 19 W），扣掉主板和灯珠待机剩这么多；
                                         实际用多少跟着底座每半秒报的预算走（电机在转、挂坠在充时自动少给）。13 W 的热要样机实测 */

typedef enum { GLOBE_FACE, GLOBE_AMBIENT, GLOBE_MUSIC, GLOBE_COVER } globe_mode_t;
typedef enum { AMBIENT_SOLID, AMBIENT_BREATHE, AMBIENT_AURORA } ambient_style_t;
/* 待机（休息）时显示什么：时钟 + 天气（默认），或者闭着的眼睛 */
typedef enum { STANDBY_CLOCK, STANDBY_EYES } standby_style_t;
typedef enum { WEATHER_NONE, WEATHER_CLEAR, WEATHER_CLOUDY, WEATHER_RAIN, WEATHER_SNOW, WEATHER_STORM, WEATHER_FOG } weather_t;
/* 碗沿上方一圈「进度光带」：专注计时、厨房计时器用 */
typedef enum { BAND_NONE, BAND_FOCUS, BAND_BREAK, BAND_TIMER } band_kind_t;
/* 戴在球上的装扮（球顶的磁场芯片认出来，见 sphere_logic.c 的 eve_magnet）：被盖住的灯不点 */
typedef enum { GLOBE_ACC_NONE, GLOBE_ACC_BAND, GLOBE_ACC_HELMET } globe_accessory_t;

typedef struct {
    float x, y, z;          /* 单位方向：x 朝右（面对伊芙看），y 朝上，z 朝前 */
    float polar;            /* 从球顶算起的极角（度） */
    float gu, gv;           /* 在表情网格里是第几列、第几行（一格 = 一颗灯） */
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
    uint32_t budget_mw;               /* 底座说现在最多能给灯多少毫瓦（0 = 不额外限制，只用下面的固定上限） */
    uint32_t t_ms;
    uint32_t boot_ms;                 /* 开机动画放到第几毫秒 */
    int booting;                      /* 1 = 正在放开机动画 */
    uint32_t shut_ms;                 /* 关机动画放到第几毫秒 */
    int shutting;                     /* 1 = 正在放关机动画 */
    int off;                          /* 1 = 关机了（全黑），globe_boot 再开 */
    int rest;                         /* 1 = 休息：眼睛暗下来、慢慢呼吸（表情由调用的人设成「睡着了」） */
    float rest_mix;                   /* 休息的程度 0–1（渐变过去） */
    /* 专辑封面 */
    uint8_t cover[GLOBE_COVER_N * GLOBE_COVER_N * 3], cover_old[GLOBE_COVER_N * GLOBE_COVER_N * 3];
    int has_cover;
    uint32_t cover_swap_ms;           /* 换封面的渐变还剩多久 */
    float cover_az;                   /* 封面中心现在转到哪个方位（度，0 = 正前方） */
    float cover_hue;                  /* 封面的主色（度）：眼睛用它 */
    float sea[GLOBE_SEA_N][GLOBE_SEA_N][3], sea_old[GLOBE_SEA_N][GLOBE_SEA_N][3];   /* 颜色的海（新、旧封面） */
    /* 待机：时钟 + 天气 */
    standby_style_t standby;
    uint8_t clock_hh, clock_mm;       /* 现在几点（球里的程序每分钟设一次；没对过时就不显示时钟） */
    int clock_valid;
    weather_t weather;
    int8_t temp_c;                    /* 气温（整数度） */
    int night;                        /* 1 = 晚上（天气画成夜空，时钟更暗） */
    float clock_mix;                  /* 时钟显示了多少 0–1（渐变） */
    /* 晨间唤醒：日出光 0–1（0 = 没有） */
    float sunrise;
    /* 进度光带 */
    band_kind_t band;
    float band_left;                  /* 还剩多少 0–1 */
    float band_flash;                 /* 时间到了闪一下：1 → 0 */
    /* 画给你看（pixel_scene.h）：盖在正前方眼睛那一块，眼睛先让开；放完自己淡出、回到眼睛 */
    globe_accessory_t accessory;      /* 现在戴着什么 */
    uint8_t covered[GLOBE_TOTAL];     /* 1 = 这颗灯被装扮盖住了，不点 */
    /* 歌词（这一首的；换封面时清掉）：第 i 句从 lyric_t[i] 毫秒开始，点阵在 lyric_cols[lyric_at[i] …] 共 lyric_w[i] 列 */
    uint32_t lyric_t[GLOBE_LYRIC_LINES];
    uint16_t lyric_at[GLOBE_LYRIC_LINES], lyric_w[GLOBE_LYRIC_LINES];
    uint16_t lyric_cols[GLOBE_LYRIC_COLS];
    uint16_t lyric_n, lyric_used;
    uint32_t lyric_ms;                /* 这首歌放了多久（放歌时才走，暂停不走） */
    pxs_t pic;
    float pic_mix;                    /* 画面显示了多少 0–1（渐变） */
    int pic_finished;                 /* 刚放完（调用的人看到后清零：要不要叮一声看 pic.flags） */
    /* 做饭：第几步 / 一共几步（0 = 不显示） */
    uint8_t step, steps;
    /* 睡前：整体亮度再乘这个（1 = 正常，慢慢降到 0） */
    float night_dim;
} globe_t;

extern globe_led_info_t GLOBE_LEDS[GLOBE_TOTAL];   /* globe_init 时算好，按输出顺序 */

void globe_init(globe_t *g, uint32_t seed);
void globe_set_mode(globe_t *g, globe_mode_t m);
void globe_set_ambient(globe_t *g, uint8_t r, uint8_t gg, uint8_t b, ambient_style_t style);
void globe_music_levels(globe_t *g, const uint8_t levels[GLOBE_BANDS]);   /* 每帧喂一次频谱 */
void globe_set_cover(globe_t *g, const uint8_t rgb[GLOBE_COVER_N * GLOBE_COVER_N * 3]);   /* 换一张专辑封面（一行行 RGB） */
void globe_boot(globe_t *g);                /* 放开机动画（放完自动变成醒着、平静的眼睛） */
void globe_shutdown(globe_t *g);            /* 放关机动画，放完全黑（g->off = 1） */
void globe_rest(globe_t *g, int on);        /* 休息：眼睛暗下来慢慢呼吸（不是全黑） */
void globe_wake(globe_t *g, int on);        /* 显示 / 收起眼睛 */
void globe_tick(globe_t *g, uint32_t dt_ms);
void globe_render(globe_t *g, uint8_t out[GLOBE_TOTAL * 3]);
uint32_t globe_power_mw(const uint8_t out[GLOBE_TOTAL * 3]);   /* 估算这一帧灯珠发光功耗 */
float globe_eye_hue(float hue);             /* 音乐颜色 → 眼睛能用的颜色（避开安全颜色） */
/* 待机、日出、进度光带、做饭步骤（都可以和眼睛一起显示） */
void globe_set_clock(globe_t *g, int hh, int mm);                       /* hh < 0：时间未知，不显示时钟 */
void globe_set_weather(globe_t *g, weather_t w, int temp_c, int night);
void globe_set_standby(globe_t *g, standby_style_t s);
void globe_set_sunrise(globe_t *g, float progress);                     /* 0–1，闹钟前慢慢加到 1 */
void globe_set_band(globe_t *g, band_kind_t kind, float left);          /* 进度光带：还剩多少 */
void globe_band_flash(globe_t *g);                                      /* 时间到了：光带闪一下 */
void globe_set_steps(globe_t *g, int step, int steps);                  /* 做饭第几步（从 1 开始），steps = 0 收起 */
void globe_set_accessory(globe_t *g, globe_accessory_t a);
void globe_lyrics_clear(globe_t *g);                                     /* 换歌：清掉歌词，从头计时 */
int globe_lyrics_add(globe_t *g, uint32_t t_ms, const uint16_t *cols, int w);   /* 加一句（按时间顺序）；放不下返回 -1 */              /* 戴上 / 摘下发箍、头盔：算好哪些灯被盖住 */
int globe_helmet_lit(const globe_t *g, int k);                          /* 戴着头盔时这颗灯露在外面吗（窗口或裙边） */
int globe_show_scene(globe_t *g, const uint8_t *data, int len);          /* 画给你看：描述不对返回 -1 */
void globe_stop_scene(globe_t *g);                                      /* 收起（比如又叫她了） */

#ifdef __cplusplus
}
#endif

#endif
