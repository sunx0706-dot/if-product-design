/*
 * 球里自己管的「时间的事」：闹钟、计时器、专注计时、睡前渐暗。**不联网也照样响**——
 * 全在球里的程序里算，大脑（云端）只是帮你设好；断网、服务器挂了，闹钟和计时器照常。
 *
 *   闹钟：几点几分、哪几天（周一到周日，0 = 只响一次），可以提前 N 分钟「日出」（球从碗沿慢慢亮起来）；
 *         响了以后：碰一下 / 说「停」就停，说「再睡一会」就 9 分钟后再响；没人管 10 分钟自己停。
 *   计时器：几秒以后响（做饭用），最多 8 个同时跑；碗沿上方的光带显示还剩多少（最快到的那个）。
 *   专注：工作 N 分钟 → 休息 M 分钟，几轮；光带显示这一段还剩多少（专注蓝、休息绿）。
 *   睡前：N 分钟里整球慢慢暗下去，最后睡着。
 *
 * 时间：计时器用开机以来的毫秒（不需要知道现在几点）；闹钟用现在的钟点（联网时对过一次，之后球自己走，
 * 底座一直供电，不断电就一直准；没对过时间时闹钟不响，计时器照常）。
 * 闹钟设好会存起来（hc_save / hc_load，板子上存进 NVS），断电重启也还在。
 */
#ifndef EVE_HOME_CLOCK_H
#define EVE_HOME_CLOCK_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define HC_MAX_ALARMS 16
#define HC_MAX_TIMERS 8
#define HC_LABEL 24
#define HC_RING_MAX_MS (10u * 60u * 1000u)   /* 闹钟没人管，响 10 分钟自己停 */
#define HC_SNOOZE_MIN 9

typedef struct {
    uint16_t id;                   /* 0 = 空位 */
    uint8_t hh, mm;
    uint8_t days;                  /* bit0 = 周一 … bit6 = 周日；0 = 只响一次（响完自己关掉） */
    uint8_t enabled;
    uint8_t sunrise_min;           /* 提前几分钟开始「日出」，0 = 不要 */
    char label[HC_LABEL];
} hc_alarm_t;

typedef struct {
    uint16_t id;                   /* 0 = 空位 */
    uint32_t start_ms, total_ms;
    char label[HC_LABEL];
} hc_timer_t;

typedef struct {
    int valid;                     /* 0 = 还不知道现在几点 */
    uint8_t hh, mm, ss;
    uint8_t wday;                  /* 0 = 周一 … 6 = 周日 */
} hc_time_t;

typedef enum { HC_FOCUS_OFF, HC_FOCUS_WORK, HC_FOCUS_BREAK } hc_focus_phase_t;

typedef struct {
    hc_alarm_t alarms[HC_MAX_ALARMS];
    hc_timer_t timers[HC_MAX_TIMERS];
    uint16_t next_id;
    /* 正在响的闹钟 */
    uint16_t ringing;              /* 闹钟编号，0 = 没在响 */
    uint32_t ring_since;
    uint16_t snooze_id;            /* 再睡一会：哪个闹钟、几点再响（开机以来的毫秒） */
    uint32_t snooze_at;
    uint16_t fired_key;            /* 这一分钟已经响过了（hh × 60 + mm + 1），免得一分钟里响好几次 */
    uint8_t stop_flag;             /* 闹钟刚停，下一次 hc_tick 报 ring_stopped */
    uint8_t ring_sunrise;          /* 正在响的闹钟有日出：响的时候球保持亮着 */
    /* 专注 */
    hc_focus_phase_t focus;
    uint32_t focus_start, work_ms, break_ms;
    uint8_t rounds, round;
    /* 睡前 */
    uint32_t bed_start, bed_ms;    /* bed_ms = 0：没在睡前模式 */
} hc_t;

/* hc_tick 每次告诉调用的人：这一刻发生了什么、灯该怎么显示 */
typedef struct {
    uint16_t alarm_rang;           /* 这一刻开始响的闹钟编号（0 = 没有） */
    uint16_t timer_done[HC_MAX_TIMERS];   /* 这一刻到点的计时器编号（0 结尾） */
    char timer_label[HC_LABEL];    /* 到点的第一个计时器的名字（念出来用） */
    int focus_changed;             /* 专注：刚换了一段（工作 → 休息、休息 → 工作、全部结束 = 3） */
    float sunrise;                 /* 日出进度 0–1 */
    int band;                      /* 0 没有、1 专注、2 休息、3 计时器（和 globe.h 的 band_kind_t 一样） */
    float band_left;
    float night_dim;               /* 睡前：整体亮度乘这个（1 = 正常） */
    int bedtime_done;              /* 睡前渐暗刚结束 */
    int ring_stopped;              /* 闹钟刚停（人按停的、或响够了自己停）：接着做「早上好」 */
} hc_events_t;

void hc_init(hc_t *h);
uint16_t hc_alarm_set(hc_t *h, uint16_t id, int hh, int mm, uint8_t days, int sunrise_min, const char *label);  /* id = 0 新建；返回编号，满了返回 0 */
int hc_alarm_delete(hc_t *h, uint16_t id);
uint16_t hc_timer_start(hc_t *h, uint32_t now_ms, uint32_t seconds, const char *label);
int hc_timer_cancel(hc_t *h, uint16_t id);          /* id = 0：全部取消 */
uint32_t hc_timer_left_ms(const hc_t *h, uint16_t id, uint32_t now_ms);
void hc_focus_start(hc_t *h, uint32_t now_ms, int work_min, int break_min, int rounds);
void hc_focus_stop(hc_t *h);
void hc_bedtime(hc_t *h, uint32_t now_ms, int dim_min);   /* dim_min = 0：取消 */
void hc_stop_ring(hc_t *h, uint32_t now_ms);        /* 碰一下 / 说「停」 */
void hc_snooze(hc_t *h, uint32_t now_ms);           /* 再睡一会 */
void hc_tick(hc_t *h, uint32_t now_ms, const hc_time_t *wall, hc_events_t *ev);

/* 天气预报的 WMO 天气代码（open-meteo 用的）→ globe.h 的 weather_t（1 晴、2 云、3 雨、4 雪、5 雷雨、6 雾） */
int hc_weather_from_wmo(int code);

/* 存 / 读闹钟（只存闹钟；计时器、专注是一时的）。buf 至少 HC_SAVE_SIZE 字节 */
#define HC_SAVE_SIZE (4 + HC_MAX_ALARMS * sizeof(hc_alarm_t))
uint32_t hc_save(const hc_t *h, uint8_t *buf);
int hc_load(hc_t *h, const uint8_t *buf, uint32_t len);

#ifdef __cplusplus
}
#endif

#endif
