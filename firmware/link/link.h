/*
 * 球 ↔ 底座通信协议（经滑环上的一对串口线）。
 *
 * 球里的 ESP32-P4 是「主人」：它决定往哪转、碗沿亮什么灯、要不要验指纹；
 * 底座的 ESP32-S3 是「手脚」：执行动作，并把静音开关、指纹结果、电机位置报上来。
 *
 * 一帧：A5 5A | 长度 | 序号 | 类型 | 内容（长度个字节）| CRC16（低字节在前）
 *   长度 = 内容的字节数（0–32）；CRC16-CCITT（初值 0xFFFF）算的是「长度、序号、类型、内容」。
 * 串口 115200 8N1。滑环有接触噪声，所以每帧都带校验，收错了直接丢掉，靠对方重发或下一次状态上报补上。
 *
 * 不碰任何硬件，可以在电脑上测试：make test。
 */
#ifndef EVE_LINK_H
#define EVE_LINK_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define LINK_MAX_PAYLOAD 32
#define LINK_MAX_FRAME (LINK_MAX_PAYLOAD + 7)
#define LINK_BAUD 115200

/* ---- 球 → 底座 ---- */
enum {
    MSG_PING = 0x01,        /* 心跳，每 500 ms 一次；底座 2 秒收不到就认为球掉线：电机停、碗沿熄灭 */
    MSG_TURN_TO = 0x10,     /* 转到某个角度：int16 角度（0.1°，-1800–1800，0 = 正前方）+ uint8 速度（0–100%） */
    MSG_TURN_STOP = 0x11,   /* 原地停下 */
    MSG_RIM = 0x20,         /* 碗沿灯：uint8 模式 + RGB + uint8 亮度 */
    MSG_AMP = 0x21,         /* 喇叭功放：uint8 开 / 关 */
    MSG_POWER = 0x22,       /* 球里现在的用电：uint16 灯珠毫瓦 + uint16 喇叭毫瓦（底座据此算还能给球多少电） */
    MSG_FP_VERIFY = 0x30,   /* 请底座等一次指纹（付款确认用）：uint8 超时秒数 */
    MSG_FP_ENROLL = 0x31,   /* 录入指纹：uint8 编号 */
    MSG_FP_DELETE = 0x32,   /* 删除指纹：uint8 编号（0xFF = 全部删除） */
    MSG_QI = 0x33,          /* 挂坠电量：uint8 1 = 已充满（停止充电）、0 = 没满（在槽里就一直充） */
};

/* ---- 底座 → 球 ---- */
enum {
    MSG_STATUS = 0x81,      /* 状态，每 500 ms 一次：uint8 标志位 + int16 当前角度（0.1°）+ uint8 故障码
                               + uint16 球这边最多能用多少毫瓦（灯珠 + 主板，底座扣掉自己、电机、喇叭、无线充后剩下的） */
    MSG_MUTE = 0x82,        /* 静音开关变了：uint8 1 = 静音（麦克风已断电）、0 = 正常 */
    MSG_ARRIVED = 0x83,     /* 转到位了：int16 角度 */
    MSG_FP_RESULT = 0x84,   /* 指纹结果：uint8 结果 + uint8 编号 + uint16 分数 */
    MSG_FP_TOUCH = 0x85,    /* 有手指放上指纹区（还没比对） */
    MSG_ACK = 0x8F,         /* 收到了：uint8 对方的序号 + uint8 0 = 好、其他 = 错误码 */
};

/* 状态标志位 */
#define ST_MUTED 0x01
#define ST_MOVING 0x02
#define ST_QI_ON 0x04
#define ST_PENDANT 0x08     /* 挂坠在槽里 */
#define ST_FP_BUSY 0x10

/* 碗沿灯模式 */
enum { RIM_OFF = 0, RIM_SOLID, RIM_BREATHE, RIM_LISTEN, RIM_THINK, RIM_CONFIRM, RIM_ERROR, RIM_SPIN, RIM_BOOT, RIM_SHUTDOWN };

/* 指纹结果 */
enum { FP_MATCH = 0, FP_NO_MATCH, FP_TIMEOUT, FP_ENROLLED, FP_ENROLL_FAIL, FP_DELETED, FP_SENSOR_ERROR };

/* 故障码 */
enum { FAULT_NONE = 0, FAULT_MOTOR = 1, FAULT_ENCODER = 2, FAULT_FP = 3, FAULT_POWER = 4 };

typedef struct {
    uint8_t type, seq, len;
    uint8_t data[LINK_MAX_PAYLOAD];
} link_msg_t;

/* 收：一个字节一个字节喂进去，凑齐一帧且校验对了返回 1，并把内容放进 out */
typedef struct {
    uint8_t buf[LINK_MAX_FRAME];
    uint8_t pos;
    uint32_t bad_crc, overflow;     /* 统计：校验错、长度不对的帧数 */
} link_rx_t;

void link_rx_init(link_rx_t *rx);
int link_rx_byte(link_rx_t *rx, uint8_t b, link_msg_t *out);

/* 发：把一条消息打成帧，返回帧长度（写进 frame，至少 LINK_MAX_FRAME 字节） */
size_t link_encode(const link_msg_t *m, uint8_t *frame);

uint16_t link_crc16(const uint8_t *p, size_t n);

/* 拼消息的小工具（小端） */
void link_msg_init(link_msg_t *m, uint8_t type, uint8_t seq);
void link_put_u8(link_msg_t *m, uint8_t v);
void link_put_u16(link_msg_t *m, uint16_t v);
void link_put_i16(link_msg_t *m, int16_t v);
uint8_t link_get_u8(const link_msg_t *m, int at);
uint16_t link_get_u16(const link_msg_t *m, int at);
int16_t link_get_i16(const link_msg_t *m, int at);

#ifdef __cplusplus
}
#endif

#endif
