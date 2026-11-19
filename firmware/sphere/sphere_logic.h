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
#include "home_clock.h"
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
#define EVE_CAM_ABOVE_EYES_DEG 1.9f   /* 摄像头（第 20.5 圈）比两眼中心（第 21 圈）高这么多度：人脸的高低换到眼睛的坐标里要加上 */
#define EVE_ROW_DEG 3.77f             /* 一圈灯 = 极角 3.77°：眼睛上下挪一格就是这么多 */
#define EVE_TURN_MIN_DEG 8.0f         /* 转身后人离正前方还差这么多以内就不再转 */
#define EVE_VOICE_LOOK_MS 4000        /* 听到有人叫，眼睛朝声音那边看多久（摄像头看到人以后就改成跟着人） */
#define EVE_BOARD_MW 2500             /* 主板自己（P4、C5、摄像头）大约用的电 */
#define EVE_LED_IDLE_MW 2000          /* 一组灯珠通电但不亮时大约用的电 */
#define EVE_SLIPRING_MW 19000         /* 滑环最多过这么多电（5V，2 路 × 2 A，留一点余量） */
#define EVE_TX_QUEUE 12
#define EVE_EVENT_LEN 256             /* 要告诉大脑的一件事（「【事件：回家】」），硬件那层用小智的 WakeWordInvoke 发出去 */
#define EVE_HOME_AWAY_MS (10u * 60u * 1000u)   /* 挂坠离开底座超过这么久再放回来，才算「回家」 */
#define EVE_FOCUS_AWAY_MS 60000       /* 专注时人走开这么久：露出疑问的表情 */
#define EVE_NEAR_SIZE 0.45f          /* 摄像头里人的框高占画面这么多（约 3 米内）：待机画面换成近处的样子（时钟、气温、日程轮流） */
#define EVE_WAKE_SIZE 0.75f          /* 再近（约 2 米内，站着的人）才醒过来看你；远处走过不叫醒。两个数要拿实物调 */
#define EVE_ALERT_FACE_MS 3000        /* 计时器到了：惊讶的表情显示多久 */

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
    int fp_enrolling;                 /* 正在录指纹（等手指按两次） */
    uint32_t peek_until;              /* 说「几点了」：这一刻之前把时钟亮出来（e->now 毫秒；0 = 没有） */
    /* 人 */
    int person;
    int person_close;                 /* 人走到了 EVE_WAKE_SIZE 那么近 */
    float person_size;
    uint32_t next_event_at;           /* 下一个日程几点开始（e->now 的毫秒；0 = 没有） */
    float person_az;                  /* 人相对伊芙正前方的方向（度，往右为正） */
    float person_el;                  /* 人脸相对摄像头正前方的高低（度，往上为正） */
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
    /* 闹钟、计时器、专注、睡前（球里自己算，断网照常） */
    hc_t hc;
    hc_time_t wall;                   /* 现在几点（硬件那层每秒设一次） */
    int ringing;                      /* 闹钟在响：硬件那层放闹铃声（球里存的声音，不联网） */
    int chimes;                       /* 要「叮」几声（计时器到了、专注换段）：硬件那层放完减掉 */
    int noise;                        /* 睡前白噪音：0 没有、1 白噪音、2 雨声、3 海浪（球里自己生成） */
    standby_style_t standby_pref;     /* 待机想显示什么（App 里选）：时钟 + 天气（默认）或闭着的眼睛 */
    int night;                        /* 睡前渐暗结束、睡着了：待机只显示闭着的眼睛，到早上闹钟响或有人叫醒为止 */
    uint32_t alert_until;             /* 计时器到了：惊讶表情到什么时候 */
    uint32_t person_seen;             /* 最近一次看到人 */
    int pendant_in;                   /* 挂坠在不在底座槽里 */
    uint32_t pendant_left;            /* 挂坠什么时候拿走的 */
    char event[EVE_EVENT_LEN];        /* 要告诉大脑的事（空 = 没有） */
    uint8_t last_fp_result;           /* 最近一次指纹结果（0xFF = 没有） */
    uint8_t last_fp_id;
    globe_accessory_t mag_seen;      /* 磁场芯片最近一次看出来的 */
    uint8_t mag_same;                 /* 连着几次一样 */
} eve_t;

void eve_init(eve_t *e, uint32_t seed);
void eve_app_state(eve_t *e, eve_app_t s);
int eve_emotion(eve_t *e, const char *name);        /* 大脑 / 小智给的表情名 → 用哪个表情；返回表情编号，不认识返回 -1 */
void eve_talk_level(eve_t *e, uint8_t level);
void eve_person(eve_t *e, int present, float az_deg, float el_deg, float size);   /* el：人脸比摄像头正前方高多少度（往上为正）；size：框高占画面的比例（越大越近） */
void eve_next_event(eve_t *e, int minutes);   /* 大脑说下一个日程还有几分钟（-1 = 今天没有了）；球自己往下数 */
/* 听到有人说话（唤醒词、或在听的时候开口），声音从 az_base_deg 来（底座坐标：0 = 底座正前方，往右为正）。
 * 摄像头已经看到人时不管声音；没看到时：眼睛先看过去，偏得多就转身朝那边。 */
void eve_voice(eve_t *e, float az_base_deg);
void eve_music(eve_t *e, int on);
/* 8 段频谱（低音 → 高音），每 20–30 ms 一次。按 dB 换算：0 = -90 dB，255 = -12 dB（找拍子靠它，见 globe_music_levels） */
void eve_music_levels(eve_t *e, const uint8_t levels[GLOBE_BANDS]);
void eve_cover(eve_t *e, const uint8_t rgb[GLOBE_COVER_N * GLOBE_COVER_N * 3]);   /* 放歌 + 这首歌的封面（换歌再调一次） */
void eve_ambient(eve_t *e, int on, uint8_t r, uint8_t g, uint8_t b, ambient_style_t style);
void eve_pendant_full(eve_t *e, int full);
void eve_shutdown(eve_t *e);                         /* 关机（语音说「关机」）：放关机动画，放完全黑 */
void eve_touch(eve_t *e);                            /* 有人碰了 / 按了：当作有动静 */
/* 录指纹（说「录入指纹」）：请底座进入录入，手指按两次；slot 1–200，家里每个人一个编号。结果作为事件告诉大脑 */
void eve_fp_enroll(eve_t *e, int slot);
/* 本地口令（不联网也能用，球里的离线命令词识别出来的）：
 *   light_on 开灯（整球暖光）、light_off 关灯（关掉氛围灯）、time 几点了（把时钟亮出来 8 秒）、
 *   alarm_stop 别响了、snooze 再睡五分钟、sleep 睡觉了（15 分钟慢慢暗下去）。认识就返回 1 */
#define EVE_PEEK_MS 8000
int eve_local_command(eve_t *e, const char *key);
/* 删指纹：slot 1–200；0 = 全部删除 */
void eve_fp_delete(eve_t *e, int slot);
void eve_rx_byte(eve_t *e, uint8_t b);
/* 时间的事（闹钟等的设置直接用 e->hc 和 home_clock.h 里的函数） */
void eve_set_time(eve_t *e, const hc_time_t *wall);
void eve_weather(eve_t *e, weather_t w, int temp_c);
void eve_standby(eve_t *e, standby_style_t s);
void eve_alarm_stop(eve_t *e);                       /* 说「停」（碰一下底座也会停） */
void eve_alarm_snooze(eve_t *e);                     /* 说「再睡一会」 */
void eve_bedtime(eve_t *e, int dim_min, int noise);  /* 睡前：dim_min 分钟里慢慢暗下去，放白噪音（0 不放） */
void eve_steps(eve_t *e, int step, int steps);       /* 做饭第几步 / 一共几步（steps = 0 收起） */
/* 球顶的磁场芯片（TMAG5273，读 Z 方向，单位 mT，朝球外为正）：硬件那层每 200 ms 喂一次。
 * 发箍的磁铁 N 极朝球心（读数为正）、头盔的磁铁 S 极朝球心（读数为负），什么都没戴读数接近 0。
 * 连着 3 次一样才算数（转身、手碰一下不会误判）；认出来以后被盖住的灯不点，戴上 / 摘下头盔告诉大脑一声。 */
#define EVE_MAG_ON_MT 5.0f
#define EVE_MAG_OFF_MT 2.0f
#define EVE_MAG_SAME 3
void eve_magnet(eve_t *e, float z_mt);
int eve_pop_event(eve_t *e, char out[EVE_EVENT_LEN]);   /* 有要告诉大脑的事就拷出来、返回 1 */
int eve_pop_tx(eve_t *e, uint8_t frame[LINK_MAX_FRAME]);   /* 有要发给底座的帧就返回长度，没有返回 0 */
void eve_tick(eve_t *e, uint32_t now_ms);
void eve_render(eve_t *e, uint8_t out[GLOBE_TOTAL * 3]);

#ifdef __cplusplus
}
#endif

#endif
