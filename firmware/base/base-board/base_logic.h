/*
 * 底座的「大脑以下」部分：听球里的指令，决定电机转到哪、碗沿灯怎么亮、功放和挂坠无线充开不开，
 * 把静音开关、指纹结果、电机位置报上去。
 *
 * 不碰任何硬件（电机、灯、指纹模块由 Arduino 程序 base-board.ino 去操作），所以能在电脑上测试：make test。
 *
 * 用法（每 10 ms 左右调一次）：
 *   收到串口字节 → base_rx_byte()
 *   base_tick(&b, 现在毫秒, 编码器测到的角度, 静音开关读数, 挂坠在不在)
 *   然后按 b.out 去驱动硬件；用 base_pop_tx() 取出要发给球的帧
 */
#ifndef EVE_BASE_LOGIC_H
#define EVE_BASE_LOGIC_H

#include <stdint.h>
#include "link.h"

#ifdef __cplusplus
extern "C" {
#endif

#define RIM_LEDS 24
#define BASE_BUDGET_MW 28000      /* 内置 5V 6A（30 W）电源模块，留 2 W 余量后能放心用的总功率 */
#define BASE_IDLE_MW 800          /* 底座自己：ESP32、指纹、编码器、碗沿灯平时 */
#define QI_MW 7000                /* 挂坠无线充满功率 */
#define MOTOR_MOVING_MW 2500
#define MOTOR_HOLD_MW 300
#define PING_TIMEOUT_MS 2000      /* 这么久收不到球的心跳：电机停、碗沿灭、功放关 */
#define STATUS_EVERY_MS 500
#define MUTE_DEBOUNCE_MS 30
#define MAX_SPEED_DPS 180.0f      /* 速度 100% 时每秒 180° */
#define ACCEL_DPS2 360.0f
#define SMOOTH_W 14.0f          /* 起步、停下的柔和程度（越小越柔，跟得越慢；14 ≈ 晚 0.15 秒） */
#define ARRIVE_DEG 1.5f
#define TX_QUEUE 8

enum { FP_CMD_NONE = 0, FP_CMD_VERIFY, FP_CMD_ENROLL, FP_CMD_DELETE };

typedef struct {
    float motor_target_deg;       /* 给电机控制（FOC）的目标角度，连续值（转过一圈就是 360，不回绕） */
    uint8_t motor_on;             /* 0 = 电机驱动待机（不出力） */
    uint8_t rim[RIM_LEDS][3];     /* 碗沿 24 颗灯的颜色 */
    uint8_t amp_on, qi_on;
    uint8_t fp_cmd, fp_arg;       /* 要指纹模块做的事；Arduino 程序做完调 base_fp_done() */
} base_out_t;

typedef struct {
    link_rx_t rx;
    uint8_t seq;
    uint8_t tx[TX_QUEUE][LINK_MAX_FRAME];
    uint8_t tx_len[TX_QUEUE];
    uint8_t tx_head, tx_count;

    uint32_t now, last_ping, last_status, last_tick;
    uint8_t online;

    /* 转动 */
    float pos, vel;               /* 规划出来的位置（连续角度）和速度 */
    float out_pos, out_vel;       /* 真正给电机的位置：跟着规划走，但起步、停下更柔 */
    float target;                 /* 目标（连续角度） */
    float speed;                  /* 0–1 */
    uint8_t moving, motor_fault;
    float measured;

    /* 碗沿灯 */
    uint8_t rim_mode, rim_rgb[3], rim_bright;
    uint32_t rim_since;

    /* 静音 */
    uint8_t muted, mute_raw_last;
    uint32_t mute_changed_at;

    /* 用电 */
    uint16_t sphere_mw, speaker_mw;
    uint8_t pendant_full, pendant;
    uint16_t sphere_budget_mw;   /* 算出来的：球这边最多能用多少（每次状态报给球） */

    uint8_t amp_on;
    uint8_t fp_busy;

    base_out_t out;
} base_t;

void base_init(base_t *b, float start_angle_deg);
void base_rx_byte(base_t *b, uint8_t byte);
void base_tick(base_t *b, uint32_t now_ms, float measured_deg, int mute_switch_on, int pendant_present);
int base_pop_tx(base_t *b, uint8_t *frame);          /* 有帧要发返回长度，没有返回 0 */
void base_fp_done(base_t *b, uint8_t result, uint8_t id, uint16_t score);
void base_fp_touch(base_t *b);
void base_motor_fault(base_t *b);

/* 碗沿灯的样子（单独拿出来，方便在电脑上画图检查） */
void rim_render(uint8_t mode, const uint8_t rgb[3], uint8_t bright, uint32_t t_ms, uint8_t out[RIM_LEDS][3]);

#ifdef __cplusplus
}
#endif

#endif
