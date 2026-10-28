#include "base_logic.h"

#include <math.h>
#include <string.h>

/* 安全相关的颜色固定，和眼睛上的一致，不受指令里的颜色影响 */
static const uint8_t AMBER[3] = {0xFF, 0xC2, 0x33};   /* 等你确认 */
static const uint8_t PINK[3] = {0xFF, 0x3D, 0x8B};    /* 出错 */

static void send(base_t *b, link_msg_t *m) {
    if (b->tx_count == TX_QUEUE) {                    /* 队列满了：丢掉最旧的（状态会定时重发） */
        b->tx_head = (uint8_t)((b->tx_head + 1) % TX_QUEUE);
        b->tx_count--;
    }
    int slot = (b->tx_head + b->tx_count) % TX_QUEUE;
    b->tx_len[slot] = (uint8_t)link_encode(m, b->tx[slot]);
    b->tx_count++;
}

static void reply(base_t *b, uint8_t type) {
    link_msg_t m;
    link_msg_init(&m, type, b->seq++);
    send(b, &m);
}

static void ack(base_t *b, uint8_t their_seq, uint8_t err) {
    link_msg_t m;
    link_msg_init(&m, MSG_ACK, b->seq++);
    link_put_u8(&m, their_seq);
    link_put_u8(&m, err);
    send(b, &m);
}

int base_pop_tx(base_t *b, uint8_t *frame) {
    if (!b->tx_count) return 0;
    int n = b->tx_len[b->tx_head];
    memcpy(frame, b->tx[b->tx_head], (size_t)n);
    b->tx_head = (uint8_t)((b->tx_head + 1) % TX_QUEUE);
    b->tx_count--;
    return n;
}

void base_init(base_t *b, float start_angle_deg) {
    memset(b, 0, sizeof(*b));
    link_rx_init(&b->rx);
    b->pos = b->target = b->measured = b->out_pos = start_angle_deg;
    b->speed = 0.5f;
    b->rim_bright = 160;
}

/* 目标角度（-180–180）换成离现在最近的那个连续角度：滑环能一直转，所以永远走近路 */
static float nearest(float now, float deg) {
    float d = fmodf(deg - now, 360.0f);
    if (d > 180.0f) d -= 360.0f;
    if (d < -180.0f) d += 360.0f;
    return now + d;
}

static void handle(base_t *b, const link_msg_t *m) {
    b->last_ping = b->now;                         /* 收到任何一条完好的消息，都说明球还在线 */
    b->online = 1;
    switch (m->type) {
    case MSG_PING:
        return;
    case MSG_TURN_TO: {
        int16_t a = link_get_i16(m, 0);
        uint8_t sp = link_get_u8(m, 2);
        if (a < -1800 || a > 1800 || sp == 0 || sp > 100) {
            ack(b, m->seq, 1);
            return;
        }
        b->target = nearest(b->pos, a / 10.0f);
        b->speed = sp / 100.0f;
        b->moving = 1;
        break;
    }
    case MSG_TURN_STOP:
        b->target = b->pos;
        b->moving = 0;
        b->vel = 0;
        break;
    case MSG_RIM:
        b->rim_mode = link_get_u8(m, 0) <= RIM_SHUTDOWN ? link_get_u8(m, 0) : RIM_OFF;
        for (int i = 0; i < 3; i++) b->rim_rgb[i] = link_get_u8(m, 1 + i);
        b->rim_bright = link_get_u8(m, 4);
        b->rim_since = b->now;
        break;
    case MSG_AMP:
        b->amp_on = link_get_u8(m, 0) ? 1 : 0;
        break;
    case MSG_POWER:
        b->sphere_mw = link_get_u16(m, 0);
        b->speaker_mw = link_get_u16(m, 2);
        return;
    case MSG_QI:
        b->pendant_full = link_get_u8(m, 0) ? 1 : 0;
        break;
    case MSG_FP_VERIFY:
    case MSG_FP_ENROLL:
    case MSG_FP_DELETE:
        if (b->fp_busy) {
            ack(b, m->seq, 2);                     /* 指纹模块正忙 */
            return;
        }
        b->fp_busy = 1;
        b->out.fp_cmd = m->type == MSG_FP_VERIFY ? FP_CMD_VERIFY : m->type == MSG_FP_ENROLL ? FP_CMD_ENROLL : FP_CMD_DELETE;
        b->out.fp_arg = link_get_u8(m, 0);
        break;
    default:
        ack(b, m->seq, 3);                         /* 不认识的消息 */
        return;
    }
    ack(b, m->seq, 0);
}

void base_rx_byte(base_t *b, uint8_t byte) {
    link_msg_t m;
    if (link_rx_byte(&b->rx, byte, &m)) handle(b, &m);
}

void base_fp_done(base_t *b, uint8_t result, uint8_t id, uint16_t score) {
    b->fp_busy = 0;
    b->out.fp_cmd = FP_CMD_NONE;
    link_msg_t m;
    link_msg_init(&m, MSG_FP_RESULT, b->seq++);
    link_put_u8(&m, result);
    link_put_u8(&m, id);
    link_put_u16(&m, score);
    send(b, &m);
}

void base_fp_touch(base_t *b) { reply(b, MSG_FP_TOUCH); }

static void hold(base_t *b) {                     /* 停在电机现在的位置 */
    b->pos = b->target = b->out_pos;
    b->vel = b->out_vel = 0;
    b->moving = 0;
}

void base_motor_fault(base_t *b) {
    b->motor_fault = 1;
    hold(b);
}

/* 梯形速度规划：加速、匀速、减速，到点停稳 */
static void plan(base_t *b, float dt) {
    float vmax = MAX_SPEED_DPS * b->speed;
    float err = b->target - b->pos;
    float stop_dist = b->vel * b->vel / (2.0f * ACCEL_DPS2);
    float want;
    if (fabsf(err) <= stop_dist + fabsf(b->vel) * dt) want = 0.0f;
    else want = err > 0 ? vmax : -vmax;
    float dv = ACCEL_DPS2 * dt;
    if (b->vel < want) b->vel = fminf(b->vel + dv, want);
    else if (b->vel > want) b->vel = fmaxf(b->vel - dv, want);
    float step = b->vel * dt;
    if ((err > 0 && step > err) || (err < 0 && step < err)) step = err;
    b->pos += step;
    if (fabsf(b->target - b->pos) < 0.05f && fabsf(b->vel) < ACCEL_DPS2 * dt * 1.5f) {
        b->pos = b->target;
        b->vel = 0;
    }
    /* 再让电机的目标「柔柔地」跟着规划走（临界阻尼，不会冲过头）：加速度不再一下子从 0 跳到最大，
     * 起步和停下都是慢慢带起来、慢慢收住，看起来不卡顿 */
    const float w = SMOOTH_W;
    for (float left = dt; left > 0.0f; left -= 0.004f) {
        float h = left < 0.004f ? left : 0.004f;
        float a = w * w * (b->pos - b->out_pos) - 2.0f * w * b->out_vel;
        b->out_vel += a * h;
        b->out_pos += b->out_vel * h;
    }
    if (b->pos == b->target && b->vel == 0.0f && fabsf(b->target - b->out_pos) < 0.02f && fabsf(b->out_vel) < 0.5f) {
        b->out_pos = b->target;
        b->out_vel = 0;
    }
}

static void power(base_t *b) {
    /* 挂坠无线充优先：在槽里、没充满就一直充（不因为开氛围灯、放歌而暂停）。
     * 总预算扣掉底座自己、电机、喇叭、无线充，剩下的告诉球——球里的灯据此调亮度上限。 */
    uint32_t used = (uint32_t)b->speaker_mw + BASE_IDLE_MW + (b->moving ? MOTOR_MOVING_MW : MOTOR_HOLD_MW) +
                    (b->pendant && !b->pendant_full ? QI_MW : 0);
    b->sphere_budget_mw = (uint16_t)(used < BASE_BUDGET_MW ? BASE_BUDGET_MW - used : 0);
}

void base_tick(base_t *b, uint32_t now, float measured_deg, int mute_switch_on, int pendant_present) {
    float dt = b->last_tick ? (now - b->last_tick) / 1000.0f : 0.0f;
    if (dt > 0.1f) dt = 0.1f;
    b->last_tick = now;
    b->now = now;
    b->measured = measured_deg;
    b->pendant = pendant_present ? 1 : 0;

    /* 球掉线：停下、灭灯、关功放 */
    if (b->online && now - b->last_ping > PING_TIMEOUT_MS) {
        b->online = 0;
        hold(b);
        b->rim_mode = RIM_OFF;
        b->amp_on = 0;
    }

    /* 静音开关：读数稳定 30 ms 才算数，变了马上告诉球 */
    uint8_t raw = mute_switch_on ? 1 : 0;
    if (raw != b->mute_raw_last) {
        b->mute_raw_last = raw;
        b->mute_changed_at = now;
    } else if (raw != b->muted && now - b->mute_changed_at >= MUTE_DEBOUNCE_MS) {
        b->muted = raw;
        link_msg_t m;
        link_msg_init(&m, MSG_MUTE, b->seq++);
        link_put_u8(&m, b->muted);
        send(b, &m);
    }

    if (!b->motor_fault) plan(b, dt);
    if (b->moving && b->out_pos == b->target && b->out_vel == 0.0f) {
        b->moving = 0;
        link_msg_t m;
        link_msg_init(&m, MSG_ARRIVED, b->seq++);
        float a = fmodf(b->out_pos, 360.0f);
        if (a > 180.0f) a -= 360.0f;
        if (a < -180.0f) a += 360.0f;
        link_put_i16(&m, (int16_t)lroundf(a * 10.0f));
        send(b, &m);
    }
    power(b);

    if (now - b->last_status >= STATUS_EVERY_MS || !b->last_status) {
        b->last_status = now ? now : 1;
        uint8_t qi = b->pendant && !b->pendant_full;
        link_msg_t m;
        link_msg_init(&m, MSG_STATUS, b->seq++);
        link_put_u8(&m, (uint8_t)((b->muted ? ST_MUTED : 0) | (b->moving ? ST_MOVING : 0) | (qi ? ST_QI_ON : 0) |
                                  (b->pendant ? ST_PENDANT : 0) | (b->fp_busy ? ST_FP_BUSY : 0)));
        float a = fmodf(b->measured, 360.0f);
        if (a > 180.0f) a -= 360.0f;
        if (a < -180.0f) a += 360.0f;
        link_put_i16(&m, (int16_t)lroundf(a * 10.0f));
        link_put_u8(&m, b->motor_fault ? FAULT_MOTOR : FAULT_NONE);
        link_put_u16(&m, b->sphere_budget_mw);
        send(b, &m);
    }

    b->out.motor_target_deg = b->out_pos;
    b->out.motor_on = (uint8_t)(b->online && !b->motor_fault);
    b->out.amp_on = b->amp_on;
    b->out.qi_on = (uint8_t)(b->pendant && !b->pendant_full);
    rim_render(b->rim_mode, b->rim_rgb, b->rim_bright, now - b->rim_since, b->out.rim);
}

static void put(uint8_t out[3], const uint8_t c[3], float k) {
    if (k < 0) k = 0;
    if (k > 1) k = 1;
    for (int i = 0; i < 3; i++) out[i] = (uint8_t)lroundf(c[i] * k);
}

void rim_render(uint8_t mode, const uint8_t rgb[3], uint8_t bright, uint32_t t, uint8_t out[RIM_LEDS][3]) {
    const float pi = 3.14159265f;
    float B = bright / 255.0f;
    memset(out, 0, RIM_LEDS * 3);
    for (int i = 0; i < RIM_LEDS; i++) {
        float k = 0.0f;
        const uint8_t *c = rgb;
        switch (mode) {
        case RIM_SOLID:
            k = 1.0f;
            break;
        case RIM_BREATHE:                          /* 4 秒一呼一吸，最暗也留 15%，不会完全灭掉 */
            k = 0.15f + 0.85f * (0.5f - 0.5f * cosf(2 * pi * (t % 4000) / 4000.0f));
            break;
        case RIM_LISTEN: {                         /* 在听：整圈亮，有一道很淡的光慢慢绕 */
            float ph = 2 * pi * (float)i / RIM_LEDS - 2 * pi * (t % 3000) / 3000.0f;
            k = 0.7f + 0.3f * cosf(ph);
            break;
        }
        case RIM_THINK: {                          /* 在想：一颗带尾巴的光点转圈，1.2 秒一圈 */
            float head = RIM_LEDS * (t % 1200) / 1200.0f;
            float d = fmodf(head - i + RIM_LEDS, (float)RIM_LEDS);
            k = d < 6.0f ? 1.0f - d / 6.0f : 0.0f;
            break;
        }
        case RIM_CONFIRM:                          /* 等你确认：固定琥珀色，1.5 秒一次缓慢明暗 */
            c = AMBER;
            k = 0.45f + 0.55f * (0.5f - 0.5f * cosf(2 * pi * (t % 1500) / 1500.0f));
            break;
        case RIM_ERROR:                            /* 出错：固定粉红，先快闪两下，然后常亮 */
            c = PINK;
            k = (t < 800 && (t / 200) % 2 == 1) ? 0.0f : 1.0f;
            break;
        case RIM_BOOT: {                           /* 开机：黑一下 → 一颗带尾巴的光点从正前方出发绕一圈 → 整圈亮一下再慢慢暗下去（光「流进」球里） */
            if (t < 400) break;
            if (t < 1200) {
                float head = RIM_LEDS * (t - 400) / 800.0f;
                float d = head - i;
                k = d >= 0.0f && d < 5.0f ? 1.0f - d / 5.0f : 0.0f;
            } else if (t < 2400) {
                float u = (t - 1200) / 1200.0f;
                k = 0.6f * (1.0f - u) * (1.0f - u);
            }
            break;
        }
        case RIM_SHUTDOWN: {                       /* 关机：开机倒过来——光沉回碗沿（整圈慢慢亮起来）→ 收成一个光点往回绕一圈 → 灭 */
            if (t >= 1800 && t < 2600) {
                float u = (t - 1800) / 800.0f;
                k = 0.6f * u * u;
            } else if (t >= 2600 && t < 3400) {
                float head = RIM_LEDS - RIM_LEDS * (t - 2600) / 800.0f;
                float d = i - head;
                k = d >= 0.0f && d < 5.0f ? (1.0f - d / 5.0f) * (1.0f - (t - 2600) / 800.0f) : 0.0f;
            }
            break;
        }
        case RIM_SPIN: {                           /* 一颗光点转圈（配网、更新时用） */
            int head = (int)((t / 60) % RIM_LEDS);
            k = i == head ? 1.0f : 0.0f;
            break;
        }
        default:
            k = 0.0f;
        }
        put(out[i], c, k * B);
    }
}
