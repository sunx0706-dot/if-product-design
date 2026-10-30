/*
 * 伊芙球里主控（ESP32-P4）的「行为」：什么时候醒、什么时候睡、此刻是什么表情、碗沿亮什么、转不转身、灯珠通不通电。
 *
 * 只做判断，不碰硬件，可以在电脑上测试：make test。
 * 硬件那一层（小智语音框架、灯珠驱动、串口、摄像头）把发生的事喂进来，再按这里算出的结果去驱动硬件：
 *
 *   喂进来：eve_app_state（小智的状态：在听 / 想 / 说…）、eve_emotion（大脑回的表情名）、eve_talk_level（正在念的音量）、
 *           eve_person（摄像头看到人没有、在哪个方向）、eve_voice（4 颗麦克风听出说话声从哪来）、eve_music / eve_ambient（放歌、氛围灯）、eve_rx_byte（底座串口收到的字节）
 *   每帧：  eve_tick(毫秒) → eve_render(灯珠颜色)
 *   拿出去：eve_pop_tx（发给底座的帧）、led_front_on / led_back_on（两组灯珠电源开关）
 */
#ifndef EVE_SPHERE_LOGIC_H
#define EVE_SPHERE_LOGIC_H

#include <stdint.h>
#include "globe.h"
#include "link.h"

#ifdef __cplusplus
extern "C" {
#endif

#define EVE_SLEEP_AFTER_MS 90000      /* 没人、没说话这么久就睡 */
#define EVE_PING_MS 500               /* 给底座的心跳 */
#define EVE_POWER_REPORT_MS 1000      /* 告诉底座球里用了多少电 */
#define EVE_BASE_LOST_MS 2000         /* 这么久收不到底座的状态：认为底座掉线 */
#define EVE_MUTE_FACE_MS 3000         /* 拨静音开关后，静音的样子显示多久 */
#define EVE_GAZE_DEG 25.0f            /* 人在正前方 ±25° 以内：只动眼睛；再偏就转身 */
#define EVE_TURN_MIN_DEG 8.0f         /* 转身后人离正前方还差这么多以内就不再转 */
#define EVE_VOICE_LOOK_MS 4000        /* 听到有人叫，眼睛朝声音那边看多久（摄像头看到人以后就改成跟着人） */
#define EVE_BOARD_MW 2500             /* 主板自己（P4、C5、摄像头）大约用的电 */
#define EVE_LED_IDLE_MW 2000          /* 一组灯珠通电但不亮时大约用的电 */
#define EVE_TX_QUEUE 12

/* 小智框架的状态（硬件那层把小智的 DeviceState 换成这个） */
typedef enum {
    EVE_APP_STARTING,                 /* 刚开机、连网中 */
    EVE_APP_SETUP,                    /* 等着配网 */
    EVE_APP_IDLE,                     /* 没在对话 */
    EVE_APP_LISTENING,                /* 在听你说 */
    EVE_APP_THINKING,                 /* 你说完了，在等大脑回话 */
    EVE_APP_SPEAKING,                 /* 在说话 */
    EVE_APP_ERROR,                    /* 连不上、出错 */
} eve_app_t;

typedef struct {
    globe_t globe;
    eve_app_t app;
    int asleep;                       /* 休息：没人、没说话一阵子了。眼睛闭上、暗暗地呼吸（不是全黑） */
    int off;                          /* 关机了：全黑、喇叭关；按一下底座指纹区才开机 */
    uint32_t now, last_activity;
    face_id_t speak_face;             /* 这次说话用的表情（大脑给的） */
    int confirm_pending;              /* 正在等你确认（付款、发消息） */
    /* 人 */
    int person;
    float person_az;                  /* 人相对伊芙正前方的方向（度，往右为正） */
    float voice_az;                   /* 最近一次说话声的方向（底座坐标，度） */
    uint32_t voice_until;
    /* 底座 */
    int base_online, muted, pendant_full, sent_pendant_full;
    uint32_t base_seen;
    float base_angle;                 /* 底座报的当前角度（度） */
    int turning;
    uint16_t budget_mw;               /* 底座说球这边最多能用多少 */
    uint32_t mute_face_until;
    /* 灯光模式 */
    int music, ambient;
    int cover;                       /* 1 = 放歌时有专辑封面（整球是封面颜色的海，封面浮在上面转） */
    /* 输出 */
    int led_front_on, led_back_on;    /* 两组灯珠电源开关（前两片 / 后一片） */
    int amp_on;
    uint8_t rim_mode, rim_rgb[3], rim_bright;
    uint32_t last_ping, last_power;
    uint8_t tx[EVE_TX_QUEUE][LINK_MAX_FRAME];
    uint8_t tx_len[EVE_TX_QUEUE];
    uint8_t tx_head, tx_count, seq;
    link_rx_t rx;
    uint8_t last_fp_result;           /* 最近一次指纹结果（0xFF = 没有） */
    uint8_t last_fp_id;
} eve_t;

void eve_init(eve_t *e, uint32_t seed);
void eve_app_state(eve_t *e, eve_app_t s);
int eve_emotion(eve_t *e, const char *name);        /* 大脑 / 小智给的表情名 → 用哪个表情；返回表情编号，不认识返回 -1 */
void eve_talk_level(eve_t *e, uint8_t level);
void eve_person(eve_t *e, int present, float az_deg);
/* 听到有人说话（唤醒词、或在听的时候开口），声音从 az_base_deg 来（底座坐标：0 = 底座正前方，往右为正）。
 * 摄像头已经看到人时不管声音；没看到时：眼睛先看过去，偏得多就转身朝那边。 */
void eve_voice(eve_t *e, float az_base_deg);
void eve_music(eve_t *e, int on);
void eve_music_levels(eve_t *e, const uint8_t levels[GLOBE_BANDS]);
void eve_cover(eve_t *e, const uint8_t rgb[GLOBE_COVER_N * GLOBE_COVER_N * 3]);   /* 放歌 + 这首歌的封面（换歌再调一次） */
void eve_ambient(eve_t *e, int on, uint8_t r, uint8_t g, uint8_t b, ambient_style_t style);
void eve_pendant_full(eve_t *e, int full);
void eve_shutdown(eve_t *e);                         /* 关机（语音说「关机」）：放关机动画，放完全黑 */
void eve_touch(eve_t *e);                            /* 有人碰了 / 按了：当作有动静 */
void eve_rx_byte(eve_t *e, uint8_t b);
int eve_pop_tx(eve_t *e, uint8_t frame[LINK_MAX_FRAME]);   /* 有要发给底座的帧就返回长度，没有返回 0 */
void eve_tick(eve_t *e, uint32_t now_ms);
void eve_render(eve_t *e, uint8_t out[GLOBE_TOTAL * 3]);

#ifdef __cplusplus
}
#endif

#endif
