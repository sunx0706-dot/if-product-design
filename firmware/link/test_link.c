/* 在电脑上测试通信协议：make test */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "link.h"

static int feed(link_rx_t *rx, const uint8_t *p, size_t n, link_msg_t *out) {
    int got = 0;
    for (size_t i = 0; i < n; i++) got += link_rx_byte(rx, p[i], out);
    return got;
}

int main(void) {
    uint8_t f[LINK_MAX_FRAME];
    link_msg_t m, r;
    link_rx_t rx;

    /* 1. 打包再拆开，内容不变 */
    link_msg_init(&m, MSG_TURN_TO, 7);
    link_put_i16(&m, -455);
    link_put_u8(&m, 60);
    size_t n = link_encode(&m, f);
    assert(n == 7 + 3);
    link_rx_init(&rx);
    assert(feed(&rx, f, n, &r) == 1);
    assert(r.type == MSG_TURN_TO && r.seq == 7 && r.len == 3);
    assert(link_get_i16(&r, 0) == -455 && link_get_u8(&r, 2) == 60);

    /* 2. 前面有垃圾字节、帧头被打断（A5 A5 5A），都能找回帧头 */
    uint8_t noisy[64] = {0x00, 0xA5, 0x13, 0xA5};
    memcpy(&noisy[4], f, n);
    link_rx_init(&rx);
    assert(feed(&rx, noisy, 4 + n, &r) == 1 && link_get_i16(&r, 0) == -455);

    /* 3. 中间一个比特翻了（滑环噪声）：校验不过，丢掉 */
    uint8_t bad[LINK_MAX_FRAME];
    memcpy(bad, f, n);
    bad[6] ^= 0x10;
    link_rx_init(&rx);
    assert(feed(&rx, bad, n, &r) == 0 && rx.bad_crc == 1);
    /* 坏帧后面紧跟一帧好的，照样收到 */
    assert(feed(&rx, f, n, &r) == 1);

    /* 4. 长度字节不合理（> 32）：丢掉，不会越界 */
    uint8_t junk[] = {0xA5, 0x5A, 200, 1, 2, 3};
    link_rx_init(&rx);
    assert(feed(&rx, junk, sizeof junk, &r) == 0 && rx.overflow == 1);

    /* 5. 空内容的消息（心跳） */
    link_msg_init(&m, MSG_PING, 255);
    n = link_encode(&m, f);
    link_rx_init(&rx);
    assert(n == 7 && feed(&rx, f, n, &r) == 1 && r.type == MSG_PING && r.len == 0);

    /* 6. 最长的消息，以及读越界时返回 0 */
    link_msg_init(&m, MSG_RIM, 1);
    for (int i = 0; i < 40; i++) link_put_u8(&m, (uint8_t)i);   /* 超过 32 的部分丢掉 */
    assert(m.len == LINK_MAX_PAYLOAD);
    n = link_encode(&m, f);
    link_rx_init(&rx);
    assert(feed(&rx, f, n, &r) == 1 && r.len == 32 && r.data[31] == 31 && link_get_u8(&r, 40) == 0);

    /* 7. 随机噪声里夹着 1000 帧：一帧不丢、不错 */
    srand(1);
    link_rx_init(&rx);
    int ok = 0;
    for (int k = 0; k < 1000; k++) {
        int junk_n = rand() % 6;
        for (int j = 0; j < junk_n; j++) {
            uint8_t b = (uint8_t)(rand() & 0xFF);
            if (b == 0xA5) b = 0;            /* 噪声里真出现 A5 5A 的情况由第 2、3 项覆盖 */
            ok -= link_rx_byte(&rx, b, &r);
        }
        link_msg_init(&m, MSG_STATUS, (uint8_t)k);
        link_put_u8(&m, (uint8_t)k);
        link_put_i16(&m, (int16_t)(k * 3 - 1500));
        n = link_encode(&m, f);
        if (feed(&rx, f, n, &r) == 1 && r.seq == (uint8_t)k && link_get_i16(&r, 1) == k * 3 - 1500) ok++;
    }
    assert(ok == 1000);

    printf("link: 全部通过\n");
    return 0;
}
