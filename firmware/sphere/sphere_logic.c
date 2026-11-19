#include "sphere_logic.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

static const uint8_t EYE_RGB[3] = {0x56, 0xDE, 0xFF};    /* 平时的眼睛颜色，碗沿状态光也用它 */

/* ---- 发给底座 ---- */

static void send(eve_t *e, link_msg_t *m) {
    if (e->tx_count == EVE_TX_QUEUE) {                     /* 队列满了：丢掉最旧的（心跳、状态反正会再发） */
        e->tx_head = (uint8_t)((e->tx_head + 1) % EVE_TX_QUEUE);
        e->tx_count--;
    }
    int i = (e->tx_head + e->tx_count) % EVE_TX_QUEUE;
    e->tx_len[i] = (uint8_t)link_encode(m, e->tx[i]);
    e->tx_count++;
}

int eve_pop_tx(eve_t *e, uint8_t frame[LINK_MAX_FRAME]) {
    if (!e->tx_count) return 0;
    int n = e->tx_len[e->tx_head];
    memcpy(frame, e->tx[e->tx_head], n);
    e->tx_head = (uint8_t)((e->tx_head + 1) % EVE_TX_QUEUE);
    e->tx_count--;
    return n;
}

static void set_rim(eve_t *e, uint8_t mode, const uint8_t rgb[3], uint8_t bright) {
    if (mode == e->rim_mode && bright == e->rim_bright && !memcmp(rgb, e->rim_rgb, 3)) return;
    e->rim_mode = mode;
    memcpy(e->rim_rgb, rgb, 3);
    e->rim_bright = bright;
    link_msg_t m;
    link_msg_init(&m, MSG_RIM, e->seq++);
    link_put_u8(&m, mode);
    for (int i = 0; i < 3; i++) link_put_u8(&m, rgb[i]);
    link_put_u8(&m, bright);
    send(e, &m);
}

static void set_amp(eve_t *e, int on) {
    if (on == e->amp_on) return;
    e->amp_on = on;
    link_msg_t m;
    link_msg_init(&m, MSG_AMP, e->seq++);
    link_put_u8(&m, (uint8_t)on);
    send(e, &m);
}

static void turn_to(eve_t *e, float deg) {
    while (deg > 180.0f) deg -= 360.0f;
    while (deg < -180.0f) deg += 360.0f;
    link_msg_t m;
    link_msg_init(&m, MSG_TURN_TO, e->seq++);
    link_put_i16(&m, (int16_t)lroundf(deg * 10.0f));
    link_put_u8(&m, 60);                                   /* 60% 速度：不急不慢地转过去 */
    send(e, &m);
    e->turning = 1;
}

/* ---- 表情名 ---- */

/* 小智框架的标准表情名 → 伊芙的表情。大脑（brain/）直接回伊芙自己的表情名，那些直接用。 */
static const struct { const char *from, *to; } EMOTION_MAP[] = {
    {"neutral", "calm"}, {"happy", "happy"}, {"laughing", "laugh"}, {"funny", "lol"}, {"sad", "sad"},
    {"angry", "angry"}, {"crying", "cry"}, {"loving", "love"}, {"embarrassed", "shy"}, {"surprised", "surprised"},
    {"shocked", "exclaim"}, {"thinking", "thinking"}, {"winking", "wink"}, {"cool", "cool"}, {"relaxed", "content"},
    {"delicious", "joy"}, {"kissy", "kiss"}, {"confident", "proud"}, {"sleepy", "sleepy"}, {"silly", "cute"},
    {"confused", "puzzled"},
};

int eve_emotion(eve_t *e, const char *name) {
    int id = face_find(name);
    for (unsigned i = 0; id < 0 && name && i < sizeof(EMOTION_MAP) / sizeof(EMOTION_MAP[0]); i++)
        if (!strcmp(name, EMOTION_MAP[i].from)) id = face_find(EMOTION_MAP[i].to);
    if (id < 0) return -1;
    if (id == FACE_MUTE || id == FACE_ERROR) return -1;   /* 这两个只由硬件状态决定，大脑不能随便摆 */
    e->confirm_pending = id == FACE_CONFIRM;
    if (e->confirm_pending) {                               /* 等你确认：请底座等一次指纹 */
        link_msg_t m;
        link_msg_init(&m, MSG_FP_VERIFY, e->seq++);
        link_put_u8(&m, 30);
        send(e, &m);
    }
    e->speak_face = (face_id_t)id;
    e->last_activity = e->now;
    return id;
}

/* ---- 喂进来的事 ---- */

static void wake(eve_t *e) {
    e->last_activity = e->now;
    if (e->off) return;                                     /* 关机了：说话、有人走过都不醒，只有碰指纹区才开机 */
    e->night = 0;
    if (e->asleep) {
        e->asleep = 0;
        globe_rest(&e->globe, 0);
    }
}

void eve_shutdown(eve_t *e) {
    if (e->off || e->globe.shutting) return;
    e->music = e->ambient = e->cover = 0;
    e->confirm_pending = 0;
    e->asleep = 0;
    globe_rest(&e->globe, 0);
    globe_shutdown(&e->globe);
}

static void power_on(eve_t *e) {                            /* 关机后碰一下指纹区：重新开机 */
    e->off = 0;
    e->asleep = 0;
    e->app = EVE_APP_IDLE;
    e->last_activity = e->now;
    globe_boot(&e->globe);
}

void eve_init(eve_t *e, uint32_t seed) {
    memset(e, 0, sizeof(*e));
    globe_init(&e->globe, seed);
    globe_boot(&e->globe);                                  /* 一通电就放开机动画 */
    e->app = EVE_APP_STARTING;
    e->speak_face = FACE_CALM;
    e->rim_mode = 0xFF;                                     /* 让第一次一定发出去 */
    e->last_fp_result = 0xFF;
    e->led_front_on = 1;
    hc_init(&e->hc);
    link_rx_init(&e->rx);
}

/* ---- 时间的事 ---- */

static void post_event(eve_t *e, const char *text) {
    strncpy(e->event, text, EVE_EVENT_LEN - 1);
    e->event[EVE_EVENT_LEN - 1] = 0;
}

int eve_pop_event(eve_t *e, char out[EVE_EVENT_LEN]) {
    if (!e->event[0]) return 0;
    memcpy(out, e->event, EVE_EVENT_LEN);
    e->event[0] = 0;
    return 1;
}

void eve_set_time(eve_t *e, const hc_time_t *wall) {
    e->wall = *wall;
    globe_set_clock(&e->globe, wall->valid ? wall->hh : -1, wall->mm);
    globe_set_weather(&e->globe, e->globe.weather, e->globe.temp_c, wall->valid && (wall->hh >= 19 || wall->hh < 6));
}

void eve_weather(eve_t *e, weather_t w, int temp_c) {
    globe_set_weather(&e->globe, w, temp_c, e->wall.valid && (e->wall.hh >= 19 || e->wall.hh < 6));
}

void eve_standby(eve_t *e, standby_style_t st) { e->standby_pref = st; }
void eve_alarm_stop(eve_t *e) { hc_stop_ring(&e->hc, e->now); }
void eve_alarm_snooze(eve_t *e) { hc_snooze(&e->hc, e->now); }

void eve_bedtime(eve_t *e, int dim_min, int noise) {
    hc_bedtime(&e->hc, e->now, dim_min);
    e->noise = noise;
    e->music = e->cover = 0;                                /* 睡前把歌停掉（白噪音另外放） */
    eve_ambient(e, dim_min > 0, 255, 140, 60, AMBIENT_BREATHE);   /* 暖暖的光慢慢暗下去 */
}

void eve_magnet(eve_t *e, float z_mt) {
    globe_accessory_t now = e->mag_seen;
    if (z_mt > EVE_MAG_ON_MT) now = GLOBE_ACC_BAND;
    else if (z_mt < -EVE_MAG_ON_MT) now = GLOBE_ACC_HELMET;
    else if (fabsf(z_mt) < EVE_MAG_OFF_MT) now = GLOBE_ACC_NONE;          /* 中间那一段：保持原样（不来回跳） */
    e->mag_same = now == e->mag_seen ? (uint8_t)(e->mag_same < 255 ? e->mag_same + 1 : 255) : 1;
    e->mag_seen = now;
    if (e->mag_same < EVE_MAG_SAME || now == e->globe.accessory) return;
    globe_accessory_t was = e->globe.accessory;
    globe_set_accessory(&e->globe, now);
    if (now == GLOBE_ACC_HELMET) post_event(e, "【事件：戴上头盔】主人给伊芙戴上了头盔：现在只有正面的脸露着，整球的氛围灯要先摘下头盔");
    else if (was == GLOBE_ACC_HELMET) post_event(e, "【事件：摘下头盔】主人把伊芙的头盔摘下来了：整个球又都能亮了");
}

void eve_steps(eve_t *e, int step, int steps) { globe_set_steps(&e->globe, step, steps); }

static void clock_tick(eve_t *e) {
    hc_events_t ev;
    hc_tick(&e->hc, e->now, &e->wall, &ev);
    if (ev.alarm_rang) {                                     /* 闹钟响：醒过来、放闹铃，睡前的白噪音停掉 */
        e->noise = 0;
        e->last_activity = e->now;
        wake(e);
    }
    e->ringing = e->hc.ringing != 0;
    if (ev.ring_stopped) post_event(e, "【事件：早上叫醒】闹钟刚停，跟主人说早上好，简单说今天的天气、日程和最要紧的待办");
    globe_set_sunrise(&e->globe, ev.sunrise);
    globe_set_band(&e->globe, (band_kind_t)ev.band, ev.band_left);
    if (ev.timer_done[0]) {
        globe_band_flash(&e->globe);
        e->chimes += 3;
        e->alert_until = e->now + EVE_ALERT_FACE_MS;
        char buf[EVE_EVENT_LEN];
        snprintf(buf, sizeof(buf), "【事件：计时器到了】%s", ev.timer_label[0] ? ev.timer_label : "计时器");
        post_event(e, buf);
        wake(e);
    }
    if (ev.focus_changed) {
        e->chimes += ev.focus_changed == 3 ? 3 : 1;
        post_event(e, ev.focus_changed == 1 ? "【事件：专注】这一段专注结束了，提醒主人起来活动一下、喝口水"
                    : ev.focus_changed == 2 ? "【事件：专注】休息结束，开始下一段专注"
                                             : "【事件：专注】全部专注完成，夸一下主人");
    }
    e->globe.night_dim = ev.night_dim;
    if (ev.bedtime_done) {                                   /* 睡前渐暗结束：关掉暖光，睡着（只剩闭着的眼睛） */
        e->ambient = 0;
        e->night = 1;
        e->asleep = 1;
        globe_rest(&e->globe, 1);
    }
    globe_set_standby(&e->globe, e->night ? STANDBY_EYES : e->standby_pref);   /* 夜里睡着了只显示闭着的眼睛 */
}

void eve_app_state(eve_t *e, eve_app_t s) {
    if (s == EVE_APP_LISTENING || s == EVE_APP_THINKING || s == EVE_APP_SPEAKING) wake(e);
    if (s == EVE_APP_LISTENING && e->app != EVE_APP_LISTENING && !e->confirm_pending) e->speak_face = FACE_CALM;
    e->app = s;
    e->last_activity = e->now;
}

void eve_talk_level(eve_t *e, uint8_t level) { face_set_talk(&e->globe.face, e->app == EVE_APP_SPEAKING ? level : 0); }

void eve_person(eve_t *e, int present, float az_deg, float el_deg, float size) {
    int close = present && size >= (e->person_close ? EVE_WAKE_SIZE - 0.1f : EVE_WAKE_SIZE);   /* 留一点回差，不在门槛上来回跳 */
    if (close && !e->person_close) wake(e);                 /* 有人走到跟前：醒（远处走过不叫醒，待机画面换成近处的样子就够了） */
    e->person_close = close;
    e->person_size = present ? size : 0;
    globe_set_near(&e->globe, present && size >= EVE_NEAR_SIZE);
    e->person = present;
    e->person_az = az_deg;
    e->person_el = el_deg;
    if (close) e->last_activity = e->now;               /* 远处有人不算「有动静」：她照样去休息、显示大时钟 */
}

static float wrap180(float d) {
    while (d > 180.0f) d -= 360.0f;
    while (d < -180.0f) d += 360.0f;
    return d;
}

void eve_voice(eve_t *e, float az_base_deg) {
    wake(e);
    e->last_activity = e->now;
    if (e->person) return;                                  /* 看得到人：跟着人，不跟声音 */
    e->voice_az = az_base_deg;
    e->voice_until = e->now + EVE_VOICE_LOOK_MS;
    float rel = wrap180(az_base_deg - e->base_angle);
    if (fabsf(rel) > EVE_GAZE_DEG && !e->turning && e->base_online && !e->muted) turn_to(e, az_base_deg);
}

void eve_music(eve_t *e, int on) {
    e->music = on;
    if (on) e->ambient = 0;
    else e->cover = 0;
    e->last_activity = e->now;
}

void eve_music_levels(eve_t *e, const uint8_t levels[GLOBE_BANDS]) { globe_music_levels(&e->globe, levels); }

void eve_cover(eve_t *e, const uint8_t rgb[GLOBE_COVER_N * GLOBE_COVER_N * 3]) {
    globe_set_cover(&e->globe, rgb);
    eve_music(e, 1);
    e->cover = 1;
}

void eve_ambient(eve_t *e, int on, uint8_t r, uint8_t g, uint8_t b, ambient_style_t style) {
    e->ambient = on;
    if (on) {
        e->music = 0;
        globe_set_ambient(&e->globe, r, g, b, style);
    }
    e->last_activity = e->now;
}

void eve_pendant_full(eve_t *e, int full) { e->pendant_full = full ? 1 : 0; }

void eve_next_event(eve_t *e, int minutes) {
    e->next_event_at = minutes >= 0 ? e->now + (uint32_t)minutes * 60000u + 1 : 0;
}

int eve_local_command(eve_t *e, const char *key) {
    if (!key || e->off) return 0;
    if (!strcmp(key, "light_on")) { wake(e); eve_ambient(e, 1, 255, 170, 100, AMBIENT_SOLID); }
    else if (!strcmp(key, "light_off")) { wake(e); eve_ambient(e, 0, 0, 0, 0, AMBIENT_SOLID); }
    else if (!strcmp(key, "time")) { e->peek_until = e->now + EVE_PEEK_MS; e->last_activity = e->now; }
    else if (!strcmp(key, "alarm_stop")) eve_alarm_stop(e);
    else if (!strcmp(key, "snooze")) eve_alarm_snooze(e);
    else if (!strcmp(key, "sleep")) eve_bedtime(e, 15, 0);
    else return 0;
    if (strcmp(key, "time") && strcmp(key, "sleep")) e->speak_face = FACE_HAPPY;   /* 听懂了：开心一下 */
    return 1;
}

void eve_fp_enroll(eve_t *e, int slot) {
    link_msg_t m;
    if (slot < 1 || slot > 200) slot = 1;
    link_msg_init(&m, MSG_FP_ENROLL, e->seq++);
    link_put_u8(&m, (uint8_t)slot);
    send(e, &m);
    e->fp_enrolling = 1;
    e->last_activity = e->now;
}

void eve_fp_delete(eve_t *e, int slot) {
    link_msg_t m;
    link_msg_init(&m, MSG_FP_DELETE, e->seq++);
    link_put_u8(&m, slot >= 1 && slot <= 200 ? (uint8_t)slot : 0xFF);
    send(e, &m);
}

void eve_touch(eve_t *e) {
    if (e->off) power_on(e);
    else if (e->hc.ringing) hc_stop_ring(&e->hc, e->now);   /* 闹钟在响：碰一下就停 */
    else wake(e);
}

static void on_base(eve_t *e, const link_msg_t *m) {
    e->base_seen = e->now ? e->now : 1;
    e->base_online = 1;
    switch (m->type) {
    case MSG_STATUS: {
        int muted = link_get_u8(m, 0) & ST_MUTED ? 1 : 0;
        if (muted != e->muted) {
            e->muted = muted;
            e->mute_face_until = e->now + EVE_MUTE_FACE_MS;
        }
        e->base_angle = link_get_i16(m, 1) / 10.0f;
        if (!(link_get_u8(m, 0) & ST_MOVING)) e->turning = 0;
        if (m->len >= 6) e->budget_mw = link_get_u16(m, 4);
        /* 挂坠放回槽里：离开够久了就是「回家」，让大脑说说在外面办的事、还有什么等你确认 */
        int pin = link_get_u8(m, 0) & ST_PENDANT ? 1 : 0;
        if (pin && !e->pendant_in && e->pendant_left && e->now - e->pendant_left >= EVE_HOME_AWAY_MS) {
            post_event(e, "【事件：回家】主人刚回家（挂坠放回底座），简短说说在外面办完的事和还等着确认的事");
            wake(e);
        }
        if (!pin && e->pendant_in) e->pendant_left = e->now ? e->now : 1;
        e->pendant_in = pin;
        break;
    }
    case MSG_MUTE: {
        int muted = link_get_u8(m, 0) ? 1 : 0;
        if (muted != e->muted) {
            e->muted = muted;
            e->mute_face_until = e->now + EVE_MUTE_FACE_MS;
            wake(e);                                        /* 拨开关的人就在旁边：醒过来让他看到 */
        }
        break;
    }
    case MSG_ARRIVED:
        e->turning = 0;
        e->base_angle = link_get_i16(m, 0) / 10.0f;
        break;
    case MSG_FP_RESULT:
        e->last_fp_result = link_get_u8(m, 0);
        e->last_fp_id = link_get_u8(m, 1);
        if (e->fp_enrolling && (e->last_fp_result == FP_ENROLLED || e->last_fp_result == FP_ENROLL_FAIL ||
                                e->last_fp_result == FP_TIMEOUT || e->last_fp_result == FP_SENSOR_ERROR)) {
            char buf[EVE_EVENT_LEN];
            e->fp_enrolling = 0;
            if (e->last_fp_result == FP_ENROLLED) {
                e->speak_face = FACE_HAPPY;
                snprintf(buf, sizeof buf, "【事件：指纹录好了】编号 %d 的指纹录好了，以后付款按一下底座右前方的指纹区就行。简短告诉主人", e->last_fp_id);
            } else {
                snprintf(buf, sizeof buf, "【事件：指纹没录上】%s。请主人再说一次「录入指纹」重新录",
                         e->last_fp_result == FP_TIMEOUT ? "等了太久没按" : e->last_fp_result == FP_SENSOR_ERROR ? "指纹模块没反应" : "两次按的不太一样");
            }
            post_event(e, buf);
        } else if (e->last_fp_result == FP_DELETED) {
            post_event(e, "【事件：指纹删好了】指纹已经删掉了，简短告诉主人");
        }
        if (e->confirm_pending && e->last_fp_result == FP_MATCH) {
            e->confirm_pending = 0;
            e->speak_face = FACE_HAPPY;                     /* 确认了：开心一下 */
        }
        break;
    case MSG_FP_TOUCH:
        eve_touch(e);
        break;
    default:
        break;
    }
}

void eve_rx_byte(eve_t *e, uint8_t b) {
    link_msg_t m;
    if (link_rx_byte(&e->rx, b, &m)) on_base(e, &m);
}

/* ---- 每一拍 ---- */

static face_id_t pick_face(const eve_t *e) {
    if (e->ringing) return FACE_WOW;                                   /* 闹钟在响 */
    if (e->asleep) return FACE_SLEEPING;                              /* 休息：闭着眼睛 */
    if ((int32_t)(e->alert_until - e->now) > 0) return FACE_EXCLAIM;   /* 计时器到了 */
    if (e->muted && e->now < e->mute_face_until) return FACE_MUTE;     /* 刚拨了静音 */
    if (e->confirm_pending) return FACE_CONFIRM;
    switch (e->app) {
    case EVE_APP_LISTENING: return e->muted ? FACE_MUTE : FACE_LISTENING;
    case EVE_APP_THINKING: return FACE_THINKING;
    case EVE_APP_SPEAKING: return e->speak_face;
    case EVE_APP_ERROR: return FACE_ERROR;
    case EVE_APP_SETUP: return FACE_WORKING;
    default:
        if (e->hc.focus == HC_FOCUS_WORK)                              /* 专注：认真的样子；人走开一阵子就疑问地看着 */
            return e->now - e->person_seen > EVE_FOCUS_AWAY_MS ? FACE_QUESTION : FACE_FOCUS;
        if (e->hc.focus == HC_FOCUS_BREAK) return FACE_CONTENT;
        return e->speak_face == FACE_HAPPY ? FACE_HAPPY : FACE_CALM;
    }
}

static void rim(eve_t *e) {
    static const uint8_t AMBER[3] = {0xFF, 0xC2, 0x33}, PINK[3] = {0xFF, 0x3D, 0x8B}, RED[3] = {0xFF, 0x4D, 0x4D};
    if (e->off) set_rim(e, RIM_OFF, EYE_RGB, 0);
    else if (e->globe.shutting) set_rim(e, RIM_SHUTDOWN, EYE_RGB, 200);
    else if (e->globe.booting) set_rim(e, RIM_BOOT, EYE_RGB, 200);
    else if (e->confirm_pending) set_rim(e, RIM_CONFIRM, AMBER, 255);
    else if (e->app == EVE_APP_ERROR) set_rim(e, RIM_ERROR, PINK, 255);
    else if (e->muted) set_rim(e, RIM_SOLID, RED, 120);       /* 静音：固定红色（和静音表情同色），一眼看得出麦克风关了 */
    else if (e->app == EVE_APP_SETUP || e->app == EVE_APP_STARTING) set_rim(e, RIM_SPIN, EYE_RGB, 160);
    else if (e->asleep) set_rim(e, RIM_BREATHE, EYE_RGB, 25);   /* 休息：很暗的呼吸 */
    else if (e->app == EVE_APP_LISTENING) set_rim(e, RIM_LISTEN, EYE_RGB, 200);
    else if (e->app == EVE_APP_THINKING) set_rim(e, RIM_THINK, EYE_RGB, 180);
    else if (e->app == EVE_APP_SPEAKING) set_rim(e, RIM_SOLID, EYE_RGB, 140);
    else set_rim(e, RIM_BREATHE, EYE_RGB, 60);
}

static void look(eve_t *e) {
    if (e->asleep || !e->person) {
        float g = 0;
        if (!e->asleep && (int32_t)(e->voice_until - e->now) > 0) {   /* 刚听到有人叫：眼睛朝声音那边（转身时跟着收回来） */
            g = wrap180(e->voice_az - e->base_angle) / 3.75f;
            if (g > FACE_GAZE_MAX) g = FACE_GAZE_MAX;
            if (g < -FACE_GAZE_MAX) g = -FACE_GAZE_MAX;
        }
        face_set_gaze(&e->globe.face, g, 0);
        return;
    }
    float az = e->person_az;
    /* 上下：球只能左右转，抬头低头全靠眼睛在球面上挪（往上最多约 13°，见 FACE_GAZE_UP_MAX）。人站着、她在桌上，多半要往上看 */
    float gy = -(e->person_el + EVE_CAM_ABOVE_EYES_DEG) / EVE_ROW_DEG;
    if (fabsf(az) <= EVE_GAZE_DEG) {                        /* 人在面前：只动眼睛（一格约 3.75°） */
        face_set_gaze(&e->globe.face, az / 3.75f, gy);
    } else if (!e->turning && e->base_online && !e->muted) {  /* 偏得多：转身面对他，眼睛先瞟过去 */
        face_set_gaze(&e->globe.face, az > 0 ? FACE_GAZE_MAX : -FACE_GAZE_MAX, gy);
        turn_to(e, e->base_angle + az);
    }
    (void)EVE_TURN_MIN_DEG;
}

void eve_tick(eve_t *e, uint32_t now) {
    uint32_t dt = e->now && now > e->now ? now - e->now : 0;
    e->now = now;
    if (e->base_online && now - e->base_seen > EVE_BASE_LOST_MS) e->base_online = 0;

    /* 睡：没人、没在对话、没开灯光模式，过一阵就睡 */
    if (e->person || !e->person_seen) e->person_seen = now ? now : 1;
    if (!e->off) clock_tick(e);
    if (e->next_event_at) {                                 /* 下一个日程还有几分钟：大脑 5 分钟给一次，中间自己往下数 */
        int32_t left = (int32_t)(e->next_event_at - now);
        globe_set_next_event(&e->globe, left > 0 ? (int)(left / 60000) : -1);
        if (left <= 0) e->next_event_at = 0;
    } else {
        globe_set_next_event(&e->globe, -1);
    }
    int busy = e->app == EVE_APP_LISTENING || e->app == EVE_APP_THINKING || e->app == EVE_APP_SPEAKING ||
               e->confirm_pending || e->person_close || e->ringing;   /* 远处有人不算忙：她去休息、显示大时钟 */
    if (busy) e->last_activity = now;
    if (!e->asleep && !e->off && !e->globe.shutting && !busy && now - e->last_activity >= EVE_SLEEP_AFTER_MS) {
        e->asleep = 1;                                      /* 休息：闭上眼睛，暗暗地呼吸（不是全黑） */
        globe_rest(&e->globe, 1);
    }
    if (e->peek_until) {                                    /* 「几点了」：时钟亮出来一会儿（醒着也亮），到时间收回去 */
        if ((int32_t)(e->peek_until - now) > 0) globe_rest(&e->globe, 1);
        else { e->peek_until = 0; globe_rest(&e->globe, e->asleep); }
    }
    if (e->globe.off && !e->off) e->off = 1;                 /* 关机动画放完了 */

    /* 灯光模式 */
    globe_set_mode(&e->globe, e->music ? (e->cover ? GLOBE_COVER : GLOBE_MUSIC) : e->ambient ? GLOBE_AMBIENT : GLOBE_FACE);
    /* 戴着头盔放歌：露出来的只有脸那个窗口，平时让给音乐；叫她、她在说话、等确认时眼睛才回到窗口里 */
    int helmet_music = e->music && e->globe.accessory == GLOBE_ACC_HELMET && !e->confirm_pending &&
                       e->app != EVE_APP_LISTENING && e->app != EVE_APP_THINKING && e->app != EVE_APP_SPEAKING;
    if (!e->off && !e->globe.shutting) globe_wake(&e->globe, !helmet_music);
    if (!e->globe.booting && !e->globe.shutting && !e->off) {   /* 开机、关机动画自己管表情和眼睛往哪看 */
        face_set(&e->globe.face, pick_face(e));
        look(e);
    }
    rim(e);
    set_amp(e, !e->off && (!e->asleep || e->music || e->ringing || e->chimes || e->noise));

    /* 用电：底座给的预算扣掉主板自己和灯珠待机，剩下的给灯发光 */
    uint32_t leds_on = (uint32_t)e->led_front_on + (uint32_t)e->led_back_on;
    if (e->budget_mw) {
        /* 灯能用的 = 底座这会儿给球的（不超过滑环能过的）− 主板 − 灯珠待机；globe 里再按 13 W 封顶 */
        int32_t give = e->budget_mw < EVE_SLIPRING_MW ? (int32_t)e->budget_mw : EVE_SLIPRING_MW;
        int32_t left = give - EVE_BOARD_MW - (int32_t)(leds_on * EVE_LED_IDLE_MW);
        e->globe.budget_mw = left > 500 ? (uint32_t)left : 500;
    } else {
        e->globe.budget_mw = 0;
    }

    globe_tick(&e->globe, dt);

    /* 灯珠电源：前两片在要亮眼睛或整球灯效时通电；后一片只在整球灯效时通电；睡着、眼睛灭完了全断 */
    int scene = e->globe.mode != GLOBE_FACE || e->globe.mode_fade_ms > 0;
    e->led_front_on = !e->off && (scene || e->globe.eyes > 0.0f || e->globe.shutting || e->globe.booting);
    e->led_back_on = scene;

    /* 心跳、用电、挂坠 */
    if (!e->last_ping || now - e->last_ping >= EVE_PING_MS) {
        e->last_ping = now ? now : 1;
        link_msg_t m;
        link_msg_init(&m, MSG_PING, e->seq++);
        send(e, &m);
    }
    if (!e->last_power || now - e->last_power >= EVE_POWER_REPORT_MS) {
        e->last_power = now ? now : 1;
        link_msg_t m;
        link_msg_init(&m, MSG_POWER, e->seq++);
        uint32_t led_mw = EVE_BOARD_MW + leds_on * EVE_LED_IDLE_MW + (e->globe.budget_mw ? e->globe.budget_mw : 3000);
        link_put_u16(&m, (uint16_t)(led_mw > 65535 ? 65535 : led_mw));
        link_put_u16(&m, (uint16_t)(e->amp_on ? 1500 : 0));
        send(e, &m);
    }
    if (e->pendant_full != e->sent_pendant_full) {
        e->sent_pendant_full = e->pendant_full;
        link_msg_t m;
        link_msg_init(&m, MSG_QI, e->seq++);
        link_put_u8(&m, (uint8_t)e->pendant_full);
        send(e, &m);
    }
}

void eve_render(eve_t *e, uint8_t out[GLOBE_TOTAL * 3]) {
    globe_render(&e->globe, out);
    if (!e->led_front_on && !e->led_back_on) memset(out, 0, GLOBE_TOTAL * 3);
}
