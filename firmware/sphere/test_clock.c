/* 在电脑上测试闹钟、计时器、专注、睡前（全在球里算，不联网）：make test */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "home_clock.h"

static hc_time_t at(int hh, int mm, int ss, int wday) { hc_time_t t = {1, (uint8_t)hh, (uint8_t)mm, (uint8_t)ss, (uint8_t)wday}; return t; }

int main(void) {
    static hc_t h;
    hc_events_t ev;
    hc_init(&h);

    /* 闹钟：工作日 7:30，提前 20 分钟日出 */
    uint16_t a = hc_alarm_set(&h, 0, 7, 30, 0x1F, 20, "上班");
    assert(a);
    hc_time_t w = at(7, 0, 0, 0);                         /* 周一 7:00：还没到日出 */
    hc_tick(&h, 1000, &w, &ev);
    assert(ev.sunrise == 0 && !ev.alarm_rang);
    w = at(7, 20, 0, 0);                                  /* 7:20：日出走了一半 */
    hc_tick(&h, 2000, &w, &ev);
    assert(ev.sunrise > 0.45f && ev.sunrise < 0.55f);
    w = at(7, 30, 0, 0);
    hc_tick(&h, 3000, &w, &ev);
    assert(ev.alarm_rang == a && h.ringing == a && ev.sunrise == 1);
    w = at(7, 30, 20, 0);
    hc_tick(&h, 23000, &w, &ev);                          /* 同一分钟里不会再响一次 */
    assert(!ev.alarm_rang && h.ringing == a);
    /* 再睡一会：9 分钟后再响 */
    hc_snooze(&h, 30000);
    hc_tick(&h, 31000, &w, &ev);
    assert(!h.ringing && !ev.ring_stopped);
    hc_tick(&h, 30000 + 9 * 60000, &w, &ev);
    assert(ev.alarm_rang == a);
    /* 碰一下停：报一次「停了」（接着说早上好） */
    hc_stop_ring(&h, 600000);
    hc_tick(&h, 600100, &w, &ev);
    assert(ev.ring_stopped && !h.ringing);
    hc_tick(&h, 600200, &w, &ev);
    assert(!ev.ring_stopped);
    /* 周六不响 */
    w = at(7, 29, 0, 5); hc_tick(&h, 700000, &w, &ev);
    w = at(7, 30, 0, 5); hc_tick(&h, 760000, &w, &ev);
    assert(!ev.alarm_rang && ev.sunrise == 0);
    /* 只响一次的：响完自己关；没人管 10 分钟自己停 */
    uint16_t once = hc_alarm_set(&h, 0, 23, 59, 0, 0, "");
    w = at(23, 59, 0, 5);
    hc_tick(&h, 800000, &w, &ev);
    assert(ev.alarm_rang == once && !h.alarms[1].enabled);
    hc_tick(&h, 800000 + HC_RING_MAX_MS, &w, &ev);
    assert(!h.ringing && ev.ring_stopped);
    /* 跨午夜的日出：0:10 的闹钟，23:55 就开始 */
    hc_alarm_set(&h, 0, 0, 10, 0, 30, "");
    w = at(23, 55, 0, 6);
    hc_tick(&h, 900000, &w, &ev);
    assert(ev.sunrise > 0.4f && ev.sunrise < 0.6f);
    /* 没对过时间：闹钟不响，但计时器照样走 */
    hc_time_t none = {0, 0, 0, 0, 0};
    uint16_t t1 = hc_timer_start(&h, 1000000, 180, "焯水");
    uint16_t t2 = hc_timer_start(&h, 1000000, 600, "炖汤");
    hc_tick(&h, 1090000, &none, &ev);
    assert(ev.band == 3 && ev.band_left > 0.49f && ev.band_left < 0.51f);   /* 光带跟着最快到的那个 */
    hc_tick(&h, 1180000, &none, &ev);
    assert(ev.timer_done[0] == t1 && ev.timer_done[1] == 0 && strcmp(ev.timer_label, "焯水") == 0);
    assert(hc_timer_left_ms(&h, t2, 1180000) == 420000);
    assert(hc_timer_cancel(&h, 0) == 1);

    /* 专注：25 分钟 → 休息 5 → 25，两轮；结束报 3 */
    hc_focus_start(&h, 0, 25, 5, 2);
    hc_tick(&h, 60000, NULL, &ev);
    assert(ev.band == 1 && ev.band_left > 0.95f);
    hc_tick(&h, 25 * 60000, NULL, &ev);
    assert(ev.focus_changed == 1 && h.focus == HC_FOCUS_BREAK && ev.band == 2);
    hc_tick(&h, 30 * 60000, NULL, &ev);
    assert(ev.focus_changed == 2 && h.focus == HC_FOCUS_WORK && h.round == 2);
    hc_tick(&h, 55 * 60000, NULL, &ev);
    assert(ev.focus_changed == 3 && h.focus == HC_FOCUS_OFF && ev.band == 0);

    /* 睡前：15 分钟慢慢暗 */
    hc_bedtime(&h, 0, 15);
    hc_tick(&h, 7 * 60000 + 30000, NULL, &ev);
    assert(ev.night_dim > 0.2f && ev.night_dim < 0.3f);
    hc_tick(&h, 15 * 60000, NULL, &ev);
    assert(ev.bedtime_done && ev.night_dim == 1);

    /* 存起来、重启读回来 */
    static uint8_t buf[HC_SAVE_SIZE];
    uint32_t n = hc_save(&h, buf);
    static hc_t h2;
    hc_init(&h2);
    assert(hc_load(&h2, buf, n) && h2.alarms[0].id == a && strcmp(h2.alarms[0].label, "上班") == 0);
    assert(hc_alarm_set(&h2, 0, 6, 0, 0, 0, "") > a);    /* 新编号不会和旧的撞 */
    assert(!hc_load(&h2, buf, n - 1));
    assert(hc_alarm_delete(&h2, a) && !hc_alarm_delete(&h2, a));

    assert(hc_weather_from_wmo(0) == 1 && hc_weather_from_wmo(3) == 2 && hc_weather_from_wmo(45) == 6 &&
           hc_weather_from_wmo(63) == 3 && hc_weather_from_wmo(81) == 3 && hc_weather_from_wmo(73) == 4 && hc_weather_from_wmo(95) == 5);

    printf("闹钟、计时器、专注、睡前：全部通过\n");
    return 0;
}
