#include "home_clock.h"

#include <string.h>

static void copy_label(char *dst, const char *src) {
    dst[0] = 0;
    if (!src) return;
    strncpy(dst, src, HC_LABEL - 1);
    dst[HC_LABEL - 1] = 0;
}

static uint16_t new_id(hc_t *h) {
    if (++h->next_id == 0) h->next_id = 1;
    return h->next_id;
}

void hc_init(hc_t *h) {
    memset(h, 0, sizeof(*h));
}

uint16_t hc_alarm_set(hc_t *h, uint16_t id, int hh, int mm, uint8_t days, int sunrise_min, const char *label) {
    if (hh < 0 || hh > 23 || mm < 0 || mm > 59) return 0;
    hc_alarm_t *a = NULL;
    for (int i = 0; i < HC_MAX_ALARMS && id; i++)
        if (h->alarms[i].id == id) a = &h->alarms[i];
    for (int i = 0; i < HC_MAX_ALARMS && !a; i++)
        if (!h->alarms[i].id) { a = &h->alarms[i]; a->id = id ? id : new_id(h); }
    if (!a) return 0;
    a->hh = (uint8_t)hh;
    a->mm = (uint8_t)mm;
    a->days = days & 0x7F;
    a->enabled = 1;
    a->sunrise_min = (uint8_t)(sunrise_min < 0 ? 0 : sunrise_min > 60 ? 60 : sunrise_min);
    copy_label(a->label, label);
    return a->id;
}

int hc_alarm_delete(hc_t *h, uint16_t id) {
    for (int i = 0; i < HC_MAX_ALARMS; i++)
        if (h->alarms[i].id == id) {
            memset(&h->alarms[i], 0, sizeof(hc_alarm_t));
            if (h->ringing == id) h->ringing = 0;
            if (h->snooze_id == id) h->snooze_id = 0;
            return 1;
        }
    return 0;
}

uint16_t hc_timer_start(hc_t *h, uint32_t now_ms, uint32_t seconds, const char *label) {
    for (int i = 0; i < HC_MAX_TIMERS; i++)
        if (!h->timers[i].id) {
            hc_timer_t *t = &h->timers[i];
            t->id = new_id(h);
            t->start_ms = now_ms;
            t->total_ms = seconds * 1000u;
            copy_label(t->label, label);
            return t->id;
        }
    return 0;
}

int hc_timer_cancel(hc_t *h, uint16_t id) {
    int n = 0;
    for (int i = 0; i < HC_MAX_TIMERS; i++)
        if (h->timers[i].id && (!id || h->timers[i].id == id)) { memset(&h->timers[i], 0, sizeof(hc_timer_t)); n++; }
    return n;
}

uint32_t hc_timer_left_ms(const hc_t *h, uint16_t id, uint32_t now_ms) {
    for (int i = 0; i < HC_MAX_TIMERS; i++)
        if (h->timers[i].id == id) {
            uint32_t gone = now_ms - h->timers[i].start_ms;
            return gone >= h->timers[i].total_ms ? 0 : h->timers[i].total_ms - gone;
        }
    return 0;
}

void hc_focus_start(hc_t *h, uint32_t now_ms, int work_min, int break_min, int rounds) {
    h->focus = HC_FOCUS_WORK;
    h->focus_start = now_ms;
    h->work_ms = (uint32_t)(work_min > 0 ? work_min : 25) * 60000u;
    h->break_ms = (uint32_t)(break_min > 0 ? break_min : 5) * 60000u;
    h->rounds = (uint8_t)(rounds > 0 ? rounds : 1);
    h->round = 1;
}

void hc_focus_stop(hc_t *h) { h->focus = HC_FOCUS_OFF; }

void hc_bedtime(hc_t *h, uint32_t now_ms, int dim_min) {
    h->bed_start = now_ms;
    h->bed_ms = dim_min > 0 ? (uint32_t)dim_min * 60000u : 0;
}

void hc_stop_ring(hc_t *h, uint32_t now_ms) {
    (void)now_ms;
    if (!h->ringing) return;
    h->ringing = 0;
    h->snooze_id = 0;
    h->stop_flag = 1;
}

void hc_snooze(hc_t *h, uint32_t now_ms) {
    if (!h->ringing) return;
    h->snooze_id = h->ringing;
    h->snooze_at = now_ms + HC_SNOOZE_MIN * 60000u;
    h->ringing = 0;
}

static void ring(hc_t *h, const hc_alarm_t *a, uint32_t now_ms, hc_events_t *ev) {
    h->ringing = a->id;
    h->ring_since = now_ms;
    h->ring_sunrise = a->sunrise_min > 0;
    ev->alarm_rang = a->id;
}

void hc_tick(hc_t *h, uint32_t now_ms, const hc_time_t *wall, hc_events_t *ev) {
    memset(ev, 0, sizeof(*ev));
    ev->night_dim = 1;
    /* 闹钟：到了那一分钟、今天该响 */
    if (wall && wall->valid) {
        uint16_t key = (uint16_t)(wall->hh * 60 + wall->mm + 1);
        if (key != h->fired_key) {
            h->fired_key = key;
            for (int i = 0; i < HC_MAX_ALARMS; i++) {
                hc_alarm_t *a = &h->alarms[i];
                if (!a->id || !a->enabled || a->hh != wall->hh || a->mm != wall->mm) continue;
                if (a->days && !(a->days & (1u << wall->wday))) continue;
                ring(h, a, now_ms, ev);
                if (!a->days) a->enabled = 0;                         /* 只响一次的，响完关掉 */
                break;
            }
        }
        /* 日出：离下一次响还有几秒 */
        int now_s = wall->hh * 3600 + wall->mm * 60 + wall->ss;
        for (int i = 0; i < HC_MAX_ALARMS; i++) {
            const hc_alarm_t *a = &h->alarms[i];
            if (!a->id || !a->enabled || !a->sunrise_min) continue;
            int until = a->hh * 3600 + a->mm * 60 - now_s;
            int day = wall->wday;
            if (until <= 0) { until += 86400; day = (day + 1) % 7; }
            if (a->days && !(a->days & (1u << day))) continue;
            int lead = a->sunrise_min * 60;
            if (until <= lead) {
                float p = 1.0f - (float)until / (float)lead;
                if (p > ev->sunrise) ev->sunrise = p;
            }
        }
    }
    /* 再睡一会到点了 */
    if (h->snooze_id && (int32_t)(now_ms - h->snooze_at) >= 0) {
        for (int i = 0; i < HC_MAX_ALARMS; i++)
            if (h->alarms[i].id == h->snooze_id) ring(h, &h->alarms[i], now_ms, ev);
        h->snooze_id = 0;
    }
    if (h->ringing) {
        if (h->ring_sunrise) ev->sunrise = 1;
        if (now_ms - h->ring_since >= HC_RING_MAX_MS) hc_stop_ring(h, now_ms);
    }
    if (h->stop_flag) { ev->ring_stopped = 1; h->stop_flag = 0; }
    /* 计时器 */
    int nd = 0;
    uint32_t best_left = 0xFFFFFFFFu, best_total = 1;
    for (int i = 0; i < HC_MAX_TIMERS; i++) {
        hc_timer_t *t = &h->timers[i];
        if (!t->id) continue;
        uint32_t gone = now_ms - t->start_ms;
        if (gone >= t->total_ms) {
            if (!nd) memcpy(ev->timer_label, t->label, HC_LABEL);
            ev->timer_done[nd++] = t->id;
            memset(t, 0, sizeof(*t));
            continue;
        }
        if (t->total_ms - gone < best_left) { best_left = t->total_ms - gone; best_total = t->total_ms; }
    }
    if (best_left != 0xFFFFFFFFu) { ev->band = 3; ev->band_left = (float)best_left / (float)best_total; }
    /* 专注：工作 → 休息 → 工作 …；计时器在跑时光带先给计时器 */
    if (h->focus != HC_FOCUS_OFF) {
        uint32_t len = h->focus == HC_FOCUS_WORK ? h->work_ms : h->break_ms;
        uint32_t gone = now_ms - h->focus_start;
        if (gone >= len) {
            h->focus_start = now_ms;
            if (h->focus == HC_FOCUS_WORK && h->round < h->rounds) { h->focus = HC_FOCUS_BREAK; ev->focus_changed = 1; }
            else if (h->focus == HC_FOCUS_BREAK) { h->focus = HC_FOCUS_WORK; h->round++; ev->focus_changed = 2; }
            else { h->focus = HC_FOCUS_OFF; ev->focus_changed = 3; }
            gone = 0;
            len = h->focus == HC_FOCUS_WORK ? h->work_ms : h->break_ms;
        }
        if (h->focus != HC_FOCUS_OFF && !ev->band) {
            ev->band = h->focus == HC_FOCUS_WORK ? 1 : 2;
            ev->band_left = 1.0f - (float)gone / (float)len;
        }
    }
    /* 睡前：慢慢暗下去（先快后慢，最后一点点熄掉） */
    if (h->bed_ms) {
        uint32_t gone = now_ms - h->bed_start;
        if (gone >= h->bed_ms) { h->bed_ms = 0; ev->bedtime_done = 1; ev->night_dim = 1; }
        else { float u = 1.0f - (float)gone / (float)h->bed_ms; ev->night_dim = u * u; }
    }
}

uint32_t hc_save(const hc_t *h, uint8_t *buf) {
    buf[0] = 'H'; buf[1] = 'C'; buf[2] = 1; buf[3] = HC_MAX_ALARMS;
    memcpy(buf + 4, h->alarms, sizeof(h->alarms));
    return (uint32_t)HC_SAVE_SIZE;
}

int hc_load(hc_t *h, const uint8_t *buf, uint32_t len) {
    if (len != HC_SAVE_SIZE || buf[0] != 'H' || buf[1] != 'C' || buf[2] != 1 || buf[3] != HC_MAX_ALARMS) return 0;
    memcpy(h->alarms, buf + 4, sizeof(h->alarms));
    for (int i = 0; i < HC_MAX_ALARMS; i++)
        if (h->alarms[i].id > h->next_id) h->next_id = h->alarms[i].id;
    return 1;
}

int hc_weather_from_wmo(int code) {
    if (code <= 1) return 1;                                   /* 晴、基本晴 */
    if (code <= 3) return 2;                                   /* 多云、阴 */
    if (code == 45 || code == 48) return 6;                    /* 雾 */
    if ((code >= 71 && code <= 77) || code == 85 || code == 86) return 4;   /* 雪 */
    if (code >= 95) return 5;                                  /* 雷雨 */
    if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82)) return 3; /* 毛毛雨、雨、阵雨 */
    return 2;
}
