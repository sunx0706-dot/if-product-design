/* 在电脑上测试底座逻辑：make test */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "base_logic.h"

static uint8_t seq = 100;

static void send_to(base_t *b, link_msg_t *m) {
    uint8_t f[LINK_MAX_FRAME];
    size_t n = link_encode(m, f);
    for (size_t i = 0; i < n; i++) base_rx_byte(b, f[i]);
}

static void ping(base_t *b) {
    link_msg_t m;
    link_msg_init(&m, MSG_PING, seq++);
    send_to(b, &m);
}

static void turn(base_t *b, int deci_deg, int speed) {
    link_msg_t m;
    link_msg_init(&m, MSG_TURN_TO, seq++);
    link_put_i16(&m, (int16_t)deci_deg);
    link_put_u8(&m, (uint8_t)speed);
    send_to(b, &m);
}

/* 取出底座发出来的所有帧，数一数某种消息有几条，顺便记下最后一条 */
static int drain(base_t *b, uint8_t type, link_msg_t *last) {
    uint8_t f[LINK_MAX_FRAME];
    link_rx_t rx;
    link_msg_t m;
    link_rx_init(&rx);
    int n, count = 0;
    while ((n = base_pop_tx(b, f)) > 0)
        for (int i = 0; i < n; i++)
            if (link_rx_byte(&rx, f[i], &m) && m.type == type) {
                count++;
                if (last) *last = m;
            }
    return count;
}

static uint32_t run(base_t *b, uint32_t t, uint32_t ms, int mute, int pendant) {
    static uint32_t n;
    for (uint32_t k = 0; k < ms; k += 10) {
        t += 10;
        b->now = t;                                   /* 让「收到消息的时间」用上现在的时间 */
        if (++n % 50 == 0) ping(b);
        base_tick(b, t, b->out.motor_target_deg, mute, pendant);
    }
    return t;
}

int main(void) {
    base_t b;
    link_msg_t m;
    uint32_t t = 0;

    /* 1. 开机：没收到心跳前电机不出力；收到后开始上报状态 */
    base_init(&b, 0.0f);
    base_tick(&b, 10, 0, 0, 0);
    assert(b.out.motor_on == 0);
    ping(&b);
    t = run(&b, 10, 600, 0, 0);
    assert(b.out.motor_on == 1);
    assert(drain(&b, MSG_STATUS, &m) >= 1);

    /* 2. 转到 90°：平稳加速减速，最后停在 90°，并报「到了」 */
    turn(&b, 900, 100);
    float peak = 0, prev = b.out.motor_target_deg;
    for (int k = 0; k < 300; k++) {
        t = run(&b, t, 10, 0, 0);
        float v = (b.out.motor_target_deg - prev) / 0.01f;
        prev = b.out.motor_target_deg;
        if (v > peak) peak = v;
        assert(v <= MAX_SPEED_DPS + 1.0f);          /* 不超速 */
    }
    assert(fabsf(b.out.motor_target_deg - 90.0f) < 0.01f);
    assert(peak > 150.0f);
    assert(drain(&b, MSG_ARRIVED, &m) == 1 && link_get_i16(&m, 0) == 900);

    /* 3. 从 90° 转到 -170°：走近路（往正方向转 100°），不绕远路 */
    turn(&b, -1700, 100);
    t = run(&b, t, 3000, 0, 0);
    assert(fabsf(b.out.motor_target_deg - 190.0f) < 0.01f);
    drain(&b, MSG_ARRIVED, &m);
    assert(link_get_i16(&m, 0) == -1700);

    /* 4. 不合理的指令（角度超范围）回错误，不动 */
    turn(&b, 2500, 50);
    t = run(&b, t, 100, 0, 0);
    assert(fabsf(b.out.motor_target_deg - 190.0f) < 0.01f);

    /* 5. 静音开关：抖动不算，稳定 30 ms 才报一次 */
    base_tick(&b, t + 5, 0, 1, 0);
    base_tick(&b, t + 10, 0, 0, 0);
    base_tick(&b, t + 15, 0, 1, 0);
    drain(&b, MSG_MUTE, NULL);
    t = run(&b, t + 15, 100, 1, 0);
    assert(b.muted == 1);
    assert(drain(&b, MSG_MUTE, &m) == 1 && link_get_u8(&m, 0) == 1);
    t = run(&b, t, 100, 0, 0);
    assert(b.muted == 0);

    /* 6. 挂坠充电：在槽里就一直充，灯再亮、声音再大也不停，只有挂坠说「充满了」才停；
     *    球这边能用的电 = 总预算 − 底座自己 − 电机 − 喇叭 − 无线充 */
    t = run(&b, t, 100, 0, 1);
    assert(b.out.qi_on == 1);
    link_msg_init(&m, MSG_POWER, seq++);
    link_put_u16(&m, 11000);                         /* 整球氛围灯 11 W + 喇叭 3 W */
    link_put_u16(&m, 3000);
    send_to(&b, &m);
    t = run(&b, t, 600, 0, 1);
    assert(b.out.qi_on == 1);                        /* 不暂停 */
    assert(drain(&b, MSG_STATUS, &m) >= 1);
    assert(link_get_u16(&m, 4) == BASE_BUDGET_MW - BASE_IDLE_MW - MOTOR_HOLD_MW - 3000 - QI_MW);
    link_msg_init(&m, MSG_QI, seq++);
    link_put_u8(&m, 1);                              /* 挂坠：充满了 */
    send_to(&b, &m);
    t = run(&b, t, 20, 0, 1);
    assert(b.out.qi_on == 0);
    link_msg_init(&m, MSG_QI, seq++);
    link_put_u8(&m, 0);                              /* 用了一阵，电量掉下来 */
    send_to(&b, &m);
    t = run(&b, t, 20, 0, 1);
    assert(b.out.qi_on == 1);

    /* 7. 指纹：请求 → 交给模块 → 结果回报；忙的时候再请求会被拒绝 */
    link_msg_init(&m, MSG_FP_VERIFY, seq++);
    link_put_u8(&m, 10);
    send_to(&b, &m);
    assert(b.out.fp_cmd == FP_CMD_VERIFY && b.out.fp_arg == 10);
    link_msg_init(&m, MSG_FP_ENROLL, seq++);
    link_put_u8(&m, 3);
    send_to(&b, &m);
    assert(b.out.fp_cmd == FP_CMD_VERIFY);           /* 第二个请求被拒，不覆盖 */
    drain(&b, MSG_ACK, &m);
    assert(link_get_u8(&m, 1) == 2);
    base_fp_done(&b, FP_MATCH, 1, 180);
    assert(drain(&b, MSG_FP_RESULT, &m) == 1 && link_get_u8(&m, 0) == FP_MATCH && link_get_u16(&m, 2) == 180);
    assert(b.out.fp_cmd == FP_CMD_NONE);

    /* 8. 碗沿灯：确认 / 出错用固定颜色，不管指令里给的是什么色 */
    uint8_t px[RIM_LEDS][3], blue[3] = {0, 0, 255};
    rim_render(RIM_CONFIRM, blue, 255, 750, px);
    assert(px[0][0] == 0xFF && px[0][2] < 0x40);
    rim_render(RIM_ERROR, blue, 255, 1000, px);
    assert(px[5][0] == 0xFF && px[5][1] == 0x3D);
    rim_render(RIM_THINK, blue, 255, 0, px);
    int lit = 0;
    for (int i = 0; i < RIM_LEDS; i++) lit += px[i][2] > 0;
    assert(lit >= 4 && lit <= 7);
    rim_render(RIM_BREATHE, blue, 255, 0, px);
    assert(px[0][2] > 0);                            /* 呼吸最暗时也不全灭 */

    /* 9. 球掉线 2 秒：电机停、灯灭、功放关 */
    b.now = t;
    link_msg_init(&m, MSG_RIM, seq++);
    link_put_u8(&m, RIM_SOLID);
    link_put_u8(&m, 10);
    link_put_u8(&m, 20);
    link_put_u8(&m, 30);
    link_put_u8(&m, 200);
    send_to(&b, &m);
    link_msg_init(&m, MSG_AMP, seq++);
    link_put_u8(&m, 1);
    send_to(&b, &m);
    turn(&b, 0, 20);
    for (int k = 0; k < 250; k++) {                   /* 不再发心跳 */
        t += 10;
        base_tick(&b, t, b.out.motor_target_deg, 0, 1);
    }
    assert(b.out.motor_on == 0 && b.out.amp_on == 0 && b.out.rim[0][2] == 0);
    float stop_at = b.out.motor_target_deg;
    for (int k = 0; k < 100; k++) {
        t += 10;
        base_tick(&b, t, b.out.motor_target_deg, 0, 1);
    }
    assert(fabsf(b.out.motor_target_deg - stop_at) < 3.0f);   /* 只把刹车距离走完 */

    printf("base: 全部通过\n");
    return 0;
}
