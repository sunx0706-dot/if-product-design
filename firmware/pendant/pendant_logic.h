/*
 * 伊芙挂坠（ESP32-S3）的「行为」：圆顶 17×17 小点阵显示什么、状态灯圈亮什么、什么时候震、什么时候亮屏、
 * 声音走喇叭还是耳机、要告诉大脑什么。和球里的 sphere_logic 一样：只做判断，不碰硬件，电脑上 make test。
 *
 * 喂进来：pd_app_state（小智的状态）、pd_emotion（大脑给的表情名）、pd_talk_level、pd_moved（加速度计：被拿起 / 在走动）、
 *         pd_button、pd_power（插线 / 无线充 / 充满 / 电量）、pd_notification（手机来的通知）、pd_phone_link（手机蓝牙连着没有）、
 *         pd_earphone（插了 USB-C 耳机没有）、pd_nav（导航提示）、pd_press（圆顶按下 / 松开：长按关机、长按 10 秒报警）、pd_confirm（等确认）
 * 每帧：  pd_tick(毫秒) → pd_render(灯珠颜色，按串接顺序：先 23 颗灯圈、再点阵)
 * 拿出去：led_on（灯板电源）、otg_en（给耳机供电 + 停充）、amp_on（喇叭功放）、to_earphone（声音走耳机）、
 *         pd_pop_vib（要震的样子）、pd_pop_event（要告诉大脑的事，「【事件：…】」）
 */
#ifndef EVE_PENDANT_LOGIC_H
#define EVE_PENDANT_LOGIC_H

#include <stdint.h>
#include "pendant_data.h"

#ifdef __cplusplus
extern "C" {
#endif

#define PD_SCREEN_MS 8000             /* 拿起来 / 碰一下：亮屏多久 */
#define PD_NOTIF_MS 4000              /* 来通知：灯圈闪多久 */
#define PD_NAV_MS 5000                /* 导航提示：灯圈指方向多久 */
#define PD_PHONE_LOST_MS 20000        /* 手机蓝牙断开这么久（而且挂坠刚才还在走动）：提醒手机落下了 */
#define PD_WORN_MS 120000             /* 这么久里动过 = 戴在身上 */
#define PD_FORGOT_MS 60000            /* 挂坠在底座上、手机断开这么久：挂坠忘带了 */
/* 按住圆顶（整个圆顶就是按键）：
 *   按住 3 秒：震一下 —— 这时松手 = 关机；
 *   继续按住：5 秒起灯圈一格格变红、每秒震一下（倒数）；按满 10 秒 = 报警（告诉大脑，大脑马上把位置发给紧急联系人）；
 *   报警后 30 秒里按两下 = 取消（误报，大脑会告诉联系人「没事了」）。 */
#define PD_HOLD_OFF_MS 3000
#define PD_SOS_COUNT_MS 5000
#define PD_SOS_MS 10000
#define PD_SOS_CANCEL_MS 30000
#define PD_LOW_BATTERY 10             /* 电量低于这个百分比提醒 */
#define PD_EVENT_LEN 256

typedef enum { PD_APP_STARTING, PD_APP_SETUP, PD_APP_IDLE, PD_APP_LISTENING, PD_APP_THINKING, PD_APP_SPEAKING, PD_APP_ERROR } pd_app_t;
typedef enum { PD_BTN_SHORT, PD_BTN_DOUBLE, PD_BTN_LONG } pd_button_t;
typedef enum { PD_NAV_NONE, PD_NAV_LEFT, PD_NAV_RIGHT, PD_NAV_STRAIGHT, PD_NAV_ARRIVE } pd_nav_t;
/* 震动的样子（硬件那层按这个时间表开关马达） */
typedef enum { PD_VIB_NONE, PD_VIB_TAP, PD_VIB_DOUBLE, PD_VIB_ALERT, PD_VIB_CHECKIN } pd_vib_t;

typedef struct {
    uint32_t now;
    pd_app_t app;
    int face;                         /* PD_FACE_DATA 里第几个（不含充电） */
    uint8_t talk;
    uint32_t screen_until;            /* 亮屏到什么时候 */
    uint32_t last_motion;
    /* 电 */
    int usb, qi, full, battery_pct;
    int low_warned;
    /* 等确认 */
    int confirm;
    /* 通知 */
    uint8_t notif_rgb[3];
    uint32_t notif_until;
    /* 手机 */
    int phone_linked, phone_ever;
    uint32_t phone_lost_at;
    int left_behind;                  /* 正在提醒手机落下了 */
    /* 导航 */
    pd_nav_t nav;
    uint32_t nav_until;
    /* 按住圆顶：关机 / 报警 */
    int pressed;
    uint32_t press_at;
    int hold_stage;                   /* 按住时已经到了哪一步：0、1 = 过了 3 秒（松手关机）、2 = 在倒数报警、3 = 已报警 */
    uint32_t sos_until;               /* 报警后这段时间灯圈红闪，按两下能取消 */
    int power_off;                    /* 要关机（硬件那层看到就关） */
    int sos_tick;                     /* 倒数震到第几秒了 */
    /* 耳机 */
    int earphone;
    /* 输出 */
    int led_on, otg_en, amp_on, to_earphone;
    pd_vib_t vib;
    char event[PD_EVENT_LEN];
} pd_t;

void pd_init(pd_t *p);
void pd_app_state(pd_t *p, pd_app_t s);
int pd_emotion(pd_t *p, const char *name);            /* 大脑的表情名（46 个）→ 挂坠的 4 个小表情；返回用的是第几个 */
void pd_talk_level(pd_t *p, uint8_t level);
void pd_moved(pd_t *p);                               /* 加速度计：被拿起来、在走动 */
void pd_button(pd_t *p, pd_button_t b);               /* 短按的「说话」由小智自己处理；这里管落下提醒、取消报警、亮屏 */
void pd_press(pd_t *p, int down);                     /* 圆顶按下（1）/ 松开（0）：长按关机、长按 10 秒报警 */
void pd_power(pd_t *p, int usb, int qi, int full, int battery_pct);
void pd_notification(pd_t *p, const char *app);       /* 手机来了通知（微信、短信、电话……） */
void pd_phone_link(pd_t *p, int linked);
void pd_earphone(pd_t *p, int attached);
void pd_nav(pd_t *p, pd_nav_t dir);
void pd_confirm(pd_t *p, int waiting);
void pd_tick(pd_t *p, uint32_t now_ms);
void pd_render(const pd_t *p, uint8_t out[PD_TOTAL * 3]);
pd_vib_t pd_pop_vib(pd_t *p);
int pd_pop_event(pd_t *p, char out[PD_EVENT_LEN]);
/* 震动时间表：第 i 段（从 0 开始）马达开多少毫秒、之后停多少毫秒；没有了返回 0 */
int pd_vib_step(pd_vib_t v, int i, uint16_t *on_ms, uint16_t *off_ms);

#ifdef __cplusplus
}
#endif

#endif
