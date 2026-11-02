#include "pendant_logic.h"

#include <math.h>
#include <string.h>

#define PI 3.14159265f

static const uint8_t EYE[3] = {0x56, 0xDE, 0xFF}, AMBER[3] = {0xFF, 0xC2, 0x33}, PINK[3] = {0xFF, 0x3D, 0x8B},
                     RED[3] = {0xFF, 0x4D, 0x4D}, WARM[3] = {0xFF, 0xE6, 0xC8};

static int face_index(const char *name) {
    for (int i = 0; i < PD_FACES; i++)
        if (strcmp(PD_FACE_DATA[i].name, name) == 0) return i;
    return 0;
}

static void post(pd_t *p, const char *text) {
    strncpy(p->event, text, PD_EVENT_LEN - 1);
    p->event[PD_EVENT_LEN - 1] = 0;
}

static void screen(pd_t *p, uint32_t ms) {
    if (p->now + ms > p->screen_until) p->screen_until = p->now + ms;
}

void pd_init(pd_t *p) {
    memset(p, 0, sizeof(*p));
    p->app = PD_APP_STARTING;
    p->face = face_index("calm");
    p->battery_pct = 100;
    p->screen_until = PD_SCREEN_MS;
}

void pd_app_state(pd_t *p, pd_app_t s) {
    if (s != p->app && s != PD_APP_IDLE) screen(p, PD_SCREEN_MS);
    if (s == PD_APP_LISTENING && p->app != PD_APP_LISTENING) p->face = face_index("calm");
    p->app = s;
}

int pd_emotion(pd_t *p, const char *name) {
    static const char *HAPPY[] = {"happy", "joy", "laugh", "lol", "love", "kiss", "cute", "proud", "content", "starry", "smug",
                                  "cool", "wink", "thanks", "relieved", "excited", "yummy", "music", "funny", "laughing", "loving", "kissy", "silly", "confident", "delicious", "relaxed"};
    static const char *SLEEPY[] = {"sleepy", "sleeping", "yawn", "bored", "tired"};
    static const char *SURPRISED[] = {"surprised", "wow", "exclaim", "shocked", "scared", "moved"};
    const char *pick = "calm";
    for (unsigned i = 0; i < sizeof(HAPPY) / sizeof(*HAPPY); i++) if (strcmp(name, HAPPY[i]) == 0) pick = "happy";
    for (unsigned i = 0; i < sizeof(SLEEPY) / sizeof(*SLEEPY); i++) if (strcmp(name, SLEEPY[i]) == 0) pick = "sleepy";
    for (unsigned i = 0; i < sizeof(SURPRISED) / sizeof(*SURPRISED); i++) if (strcmp(name, SURPRISED[i]) == 0) pick = "surprised";
    p->face = face_index(pick);
    return p->face;
}

void pd_talk_level(pd_t *p, uint8_t level) { p->talk = level; }

void pd_moved(pd_t *p) {
    p->last_motion = p->now ? p->now : 1;
    screen(p, PD_SCREEN_MS);
}

void pd_button(pd_t *p, pd_button_t b) {
    screen(p, PD_SCREEN_MS);
    if (b == PD_BTN_DOUBLE && (int32_t)(p->sos_until - p->now) > 0) {   /* 报警后 30 秒里按两下：取消（误报） */
        p->sos_until = 0;
        p->vib = PD_VIB_TAP;
        post(p, "【事件：取消紧急求助】主人在挂坠上按两下取消了刚才的报警（误报），告诉紧急联系人没事了");
        return;
    }
    if (p->left_behind) {                                 /* 手机落下的提醒：按一下知道了 */
        p->left_behind = 0;
        return;
    }
    (void)b;
}

void pd_power(pd_t *p, int usb, int qi, int full, int battery_pct) {
    p->usb = usb && !p->earphone;                         /* 插着耳机时 USB 口上的电是我们自己给的，不算充电 */
    p->qi = qi;
    p->full = full;
    p->battery_pct = battery_pct;
    if (battery_pct > PD_LOW_BATTERY + 5) p->low_warned = 0;
}

void pd_notification(pd_t *p, const char *app) {
    static const struct { const char *app; uint8_t rgb[3]; } COLORS[] = {
        {"微信", {0x07, 0xC1, 0x60}}, {"短信", {0x34, 0xD3, 0x99}}, {"电话", {0xFF, 0xFF, 0xFF}}, {"邮件", {0x56, 0x9C, 0xFF}},
    };
    memcpy(p->notif_rgb, WARM, 3);
    for (unsigned i = 0; i < sizeof(COLORS) / sizeof(*COLORS); i++)
        if (strcmp(app, COLORS[i].app) == 0) memcpy(p->notif_rgb, COLORS[i].rgb, 3);
    p->notif_until = p->now + PD_NOTIF_MS;
    p->vib = PD_VIB_TAP;
    screen(p, PD_NOTIF_MS);
}

void pd_phone_link(pd_t *p, int linked) {
    if (linked) {
        p->phone_linked = p->phone_ever = 1;
        p->phone_lost_at = 0;
        p->left_behind = 0;
    } else if (p->phone_linked) {
        p->phone_linked = 0;
        p->phone_lost_at = p->now ? p->now : 1;
    }
}

void pd_earphone(pd_t *p, int attached) {
    p->earphone = attached ? 1 : 0;
    if (attached) p->usb = 0;
}

void pd_nav(pd_t *p, pd_nav_t dir) {
    p->nav = dir;
    p->nav_until = p->now + PD_NAV_MS;
    /* 导航只用语音报路（念出来由硬件那层交给大脑）+ 灯圈亮那一边；不震（震动导航首版不做） */
    screen(p, PD_NAV_MS);
}

void pd_press(pd_t *p, int down) {
    screen(p, PD_SCREEN_MS);
    if (down && !p->pressed) {
        p->pressed = 1;
        p->press_at = p->now;
        p->hold_stage = 0;
    } else if (!down && p->pressed) {
        p->pressed = 0;
        if (p->hold_stage == 1) p->power_off = 1;         /* 按住 3–5 秒松手：关机 */
        p->hold_stage = 0;                                /* 倒数中途松手：不报警，什么也不做 */
    }
}

void pd_confirm(pd_t *p, int waiting) {
    if (waiting && !p->confirm) { p->vib = PD_VIB_DOUBLE; screen(p, PD_SCREEN_MS); }
    p->confirm = waiting ? 1 : 0;
}

static int docked(const pd_t *p) { return p->usb || p->qi; }

void pd_tick(pd_t *p, uint32_t now) {
    p->now = now;
    /* 手机落下了：手机蓝牙断开一阵子，挂坠刚才还戴在身上走动，又没放在底座上 */
    if (p->phone_lost_at && !p->left_behind && !docked(p) && now - p->phone_lost_at >= PD_PHONE_LOST_MS &&
        p->last_motion && now - p->last_motion < PD_WORN_MS) {
        p->left_behind = 1;
        p->phone_lost_at = 0;
        p->vib = PD_VIB_ALERT;
        screen(p, PD_SCREEN_MS * 2);
        post(p, "【事件：手机落下了】挂坠和手机断开了，提醒主人手机可能落在刚才的地方");
    }
    /* 挂坠忘带了：挂坠还放在家里底座上，手机却走远了（蓝牙断开一分钟）→ 告诉大脑，大脑在微信里提醒主人 */
    if (p->phone_lost_at && docked(p) && now - p->phone_lost_at >= PD_FORGOT_MS) {
        p->phone_lost_at = 0;
        post(p, "【事件：挂坠忘带了】挂坠还在家里底座上，手机已经走远了，在微信里提醒主人");
    }
    /* 按住圆顶：3 秒震一下（松手关机）；5 秒起每秒震一下倒数；10 秒报警 */
    if (p->pressed) {
        uint32_t held = now - p->press_at;
        screen(p, 500);
        if (p->hold_stage == 0 && held >= PD_HOLD_OFF_MS) { p->hold_stage = 1; p->vib = PD_VIB_TAP; }
        if (p->hold_stage == 1 && held >= PD_SOS_COUNT_MS) { p->hold_stage = 2; p->sos_tick = 5; p->vib = PD_VIB_CHECKIN; }
        if (p->hold_stage == 2) {
            int sec = (int)(held / 1000);
            if (sec > p->sos_tick && sec < PD_SOS_MS / 1000) { p->sos_tick = sec; p->vib = PD_VIB_CHECKIN; }
            if (held >= PD_SOS_MS) {
                p->hold_stage = 3;
                p->sos_until = now + PD_SOS_CANCEL_MS;
                p->vib = PD_VIB_ALERT;
                post(p, "【事件：紧急求助】主人在挂坠上长按 10 秒报警：马上把位置发给紧急联系人");
            }
        }
    }
    if ((int32_t)(p->sos_until - now) > 0) screen(p, 500);
    /* 电量低 */
    if (!docked(p) && p->battery_pct < PD_LOW_BATTERY && !p->low_warned) {
        p->low_warned = 1;
        p->vib = PD_VIB_DOUBLE;
        screen(p, PD_SCREEN_MS);
    }
    /* 输出 */
    int shown = (int32_t)(p->screen_until - now) > 0 || p->app == PD_APP_LISTENING || p->app == PD_APP_THINKING ||
                p->app == PD_APP_SPEAKING || p->confirm || p->left_behind || p->pressed || docked(p);
    p->otg_en = p->earphone;
    p->led_on = shown || p->otg_en;                       /* 给耳机供电用的就是灯板那路 5V，要开着 */
    p->to_earphone = p->earphone;
    p->amp_on = !p->earphone && (p->app == PD_APP_SPEAKING || p->app == PD_APP_LISTENING);
}

/* ---- 画 ---- */

static void ring_set(uint8_t *out, int i, const uint8_t rgb[3], float k) {
    for (int c = 0; c < 3; c++) {
        float v = out[i * 3 + c] + rgb[c] * fminf(fmaxf(k, 0), 1);
        out[i * 3 + c] = (uint8_t)(v > 255 ? 255 : v);
    }
}

static float angdiff(float a, float b) {
    float d = fmodf(a - b + 540.0f, 360.0f) - 180.0f;
    return fabsf(d);
}

static void draw_ring(const pd_t *p, uint8_t *out) {
    float t = p->now / 1000.0f;
    for (int i = 0; i < PD_RING; i++) {
        float a = PD_RING_DEG[i];
        if (p->left_behind) { ring_set(out, i, RED, 0.25f + 0.25f * sinf(t * 2 * PI * 1.5f)); continue; }
        if ((int32_t)(p->sos_until - p->now) > 0) { ring_set(out, i, RED, 0.2f + 0.3f * (sinf(t * 2 * PI * 2) > 0)); continue; }   /* 已报警：红闪 */
        if (p->pressed && p->hold_stage >= 2) {                                       /* 倒数：从顶上开始一格格变红，满一圈 = 报警 */
            float f = (float)(p->now - p->press_at - PD_SOS_COUNT_MS) / (PD_SOS_MS - PD_SOS_COUNT_MS);
            ring_set(out, i, RED, fmodf(90 - a + 360, 360) / 360 <= f ? 0.45f : 0.04f);
            continue;
        }
        if (p->pressed && p->hold_stage == 1) { ring_set(out, i, WARM, 0.25f); continue; }   /* 过了 3 秒：暖白一圈 = 松手关机 */
        if ((int32_t)(p->nav_until - p->now) > 0 && p->nav != PD_NAV_NONE) {
            /* 导航：往左就亮左边一段（180°），往右亮右边（0°），直走亮上面（90°），到了整圈转一下 */
            if (p->nav == PD_NAV_ARRIVE) { ring_set(out, i, EYE, angdiff(a, fmodf(t * 360, 360)) < 40 ? 0.4f : 0.05f); continue; }
            float center = p->nav == PD_NAV_LEFT ? 180 : p->nav == PD_NAV_RIGHT ? 0 : 90;
            float k = angdiff(a, center) < 50 ? 0.35f + 0.15f * sinf(t * 2 * PI * 2) : 0;
            ring_set(out, i, EYE, k);
            continue;
        }
        if ((int32_t)(p->notif_until - p->now) > 0) {       /* 通知：App 的颜色闪三下 */
            float ph = (PD_NOTIF_MS - (p->notif_until - p->now)) / 1000.0f;
            ring_set(out, i, p->notif_rgb, ph < 1.8f ? 0.35f * (0.5f + 0.5f * cosf(ph * 2 * PI / 0.6f)) : 0.08f);
            continue;
        }
        if (p->confirm) { ring_set(out, i, AMBER, 0.25f + 0.1f * sinf(t * 2 * PI)); continue; }
        if (p->app == PD_APP_ERROR) { ring_set(out, i, PINK, 0.25f); continue; }
        if (p->app == PD_APP_LISTENING) { ring_set(out, i, EYE, 0.06f + 0.3f * (angdiff(a, fmodf(t * 120, 360)) < 30)); continue; }
        if (p->app == PD_APP_THINKING || p->app == PD_APP_STARTING || p->app == PD_APP_SETUP) {
            ring_set(out, i, EYE, angdiff(a, fmodf(-t * 300, 360)) < 45 ? 0.3f : 0.03f);
            continue;
        }
        if (p->app == PD_APP_SPEAKING) { ring_set(out, i, EYE, 0.08f + 0.2f * p->talk / 255.0f); continue; }
        if (!(p->usb || p->qi) && p->battery_pct < PD_LOW_BATTERY && a > 240 && a < 300) ring_set(out, i, RED, 0.15f);
    }
}

static void draw_face(const pd_t *p, uint8_t *out) {
    uint8_t *m = out + PD_RING * 3;
    if (p->usb || p->qi) {
        if (p->full) {                                    /* 充满了：闭眼盖被子（数据里已经很暗） */
            const pd_face_t *f = &PD_FACE_DATA[face_index("charged")];
            for (int i = 0; i < PD_MATRIX; i++) {
                int v = f->cells[PD_MATRIX_CR[i][1] * PD_GRID + PD_MATRIX_CR[i][0]];
                for (int c = 0; c < 3; c++) m[i * 3 + c] = (uint8_t)(f->rgb[c] * v / 255 * 0.5f);
            }
            return;
        }
        /* 充电中：竖着的小电池，按电量从下往上填满，最上面一格在呼吸（和 mini_faces.py 一样的画法） */
        float breath = 0.5f + 0.5f * sinf(p->now / 1000.0f * 2 * PI * 0.5f);
        int filled = p->battery_pct * 7 / 100;            /* 里面 7 格 */
        for (int i = 0; i < PD_MATRIX; i++) {
            int c = PD_MATRIX_CR[i][0], r = PD_MATRIX_CR[i][1];
            float v = 0;
            if (c >= 6 && c <= 10 && r >= 4 && r <= 12 && (c == 6 || c == 10 || r == 4 || r == 12)) v = 0.45f;
            if (c >= 7 && c <= 9 && r == 3) v = 0.45f;
            if (c >= 7 && c <= 9 && r > 4 && r < 12) {
                int k = 11 - r;                           /* 从下往上第几格（0–6） */
                v = k < filled ? 1.0f : k == filled ? breath : 0;
            }
            for (int ch = 0; ch < 3; ch++) m[i * 3 + ch] = (uint8_t)(PD_CHARGING_RGB[ch] * v * 0.5f);
        }
        return;
    }
    const pd_face_t *f = &PD_FACE_DATA[p->face];
    float k = 0.55f;
    if (p->app == PD_APP_SPEAKING) k *= 0.85f + 0.15f * p->talk / 255.0f;
    for (int i = 0; i < PD_MATRIX; i++) {
        int v = f->cells[PD_MATRIX_CR[i][1] * PD_GRID + PD_MATRIX_CR[i][0]];
        for (int c = 0; c < 3; c++) m[i * 3 + c] = (uint8_t)(f->rgb[c] * v / 255 * k);
    }
}

void pd_render(const pd_t *p, uint8_t out[PD_TOTAL * 3]) {
    memset(out, 0, PD_TOTAL * 3);
    if (!p->led_on) return;
    int shown = (int32_t)(p->screen_until - p->now) > 0 || p->app != PD_APP_IDLE || p->confirm || p->left_behind ||
                p->pressed || (int32_t)(p->sos_until - p->now) > 0 || p->usb || p->qi;
    if (!shown) return;                                   /* 只是给耳机供电：灯不亮 */
    draw_face(p, out);
    draw_ring(p, out);
}

pd_vib_t pd_pop_vib(pd_t *p) {
    pd_vib_t v = p->vib;
    p->vib = PD_VIB_NONE;
    return v;
}

int pd_pop_event(pd_t *p, char out[PD_EVENT_LEN]) {
    if (!p->event[0]) return 0;
    memcpy(out, p->event, PD_EVENT_LEN);
    p->event[0] = 0;
    return 1;
}

int pd_vib_step(pd_vib_t v, int i, uint16_t *on_ms, uint16_t *off_ms) {
    /* 来消息：短震一下；等确认 / 电量低：两下；提醒、报警：长长长；报警倒数：每秒一下很轻的短震 */
    static const uint16_t TAP[] = {60, 0}, DOUBLE[] = {60, 120, 60, 0}, ALERT[] = {500, 250, 500, 250, 500, 0}, CHECKIN[] = {40, 0};
    const uint16_t *s = v == PD_VIB_TAP ? TAP : v == PD_VIB_DOUBLE ? DOUBLE : v == PD_VIB_ALERT ? ALERT : v == PD_VIB_CHECKIN ? CHECKIN : NULL;
    if (!s) return 0;
    int n = 0;
    while (1) { n++; if (s[2 * n - 1] == 0) break; }      /* 段数：每段 (开, 停)，最后一段停 = 0 */
    if (i >= n) return 0;
    *on_ms = s[2 * i];
    *off_ms = s[2 * i + 1];
    return 1;
}
