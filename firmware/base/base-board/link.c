#include "link.h"

#include <string.h>

uint16_t link_crc16(const uint8_t *p, size_t n) {
    uint16_t c = 0xFFFF;
    while (n--) {
        c ^= (uint16_t)(*p++) << 8;
        for (int i = 0; i < 8; i++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1);
    }
    return c;
}

void link_rx_init(link_rx_t *rx) { memset(rx, 0, sizeof(*rx)); }

int link_rx_byte(link_rx_t *rx, uint8_t b, link_msg_t *out) {
    if (rx->pos == 0) {
        if (b == 0xA5) rx->buf[rx->pos++] = b;
        return 0;
    }
    if (rx->pos == 1) {
        if (b == 0x5A) rx->buf[rx->pos++] = b;
        else rx->pos = (b == 0xA5) ? 1 : 0;      /* A5 A5 5A：从第二个 A5 重新开始 */
        return 0;
    }
    if (rx->pos == 2 && b > LINK_MAX_PAYLOAD) {  /* 长度不合理：丢掉，重新找帧头 */
        rx->overflow++;
        rx->pos = (b == 0xA5) ? 1 : 0;
        if (rx->pos) rx->buf[0] = 0xA5;
        return 0;
    }
    rx->buf[rx->pos++] = b;
    if (rx->pos < 5) return 0;
    uint8_t len = rx->buf[2];
    size_t total = 5u + len + 2u;
    if (rx->pos < total) return 0;
    rx->pos = 0;
    uint16_t want = (uint16_t)(rx->buf[5 + len] | (rx->buf[6 + len] << 8));
    if (link_crc16(&rx->buf[2], 3u + len) != want) {
        rx->bad_crc++;
        return 0;
    }
    out->len = len;
    out->seq = rx->buf[3];
    out->type = rx->buf[4];
    memcpy(out->data, &rx->buf[5], len);
    return 1;
}

size_t link_encode(const link_msg_t *m, uint8_t *f) {
    uint8_t len = m->len > LINK_MAX_PAYLOAD ? LINK_MAX_PAYLOAD : m->len;
    f[0] = 0xA5;
    f[1] = 0x5A;
    f[2] = len;
    f[3] = m->seq;
    f[4] = m->type;
    memcpy(&f[5], m->data, len);
    uint16_t c = link_crc16(&f[2], 3u + len);
    f[5 + len] = (uint8_t)(c & 0xFF);
    f[6 + len] = (uint8_t)(c >> 8);
    return 7u + len;
}

void link_msg_init(link_msg_t *m, uint8_t type, uint8_t seq) {
    memset(m, 0, sizeof(*m));
    m->type = type;
    m->seq = seq;
}

void link_put_u8(link_msg_t *m, uint8_t v) {
    if (m->len < LINK_MAX_PAYLOAD) m->data[m->len++] = v;
}

void link_put_u16(link_msg_t *m, uint16_t v) {
    link_put_u8(m, (uint8_t)(v & 0xFF));
    link_put_u8(m, (uint8_t)(v >> 8));
}

void link_put_i16(link_msg_t *m, int16_t v) { link_put_u16(m, (uint16_t)v); }

uint8_t link_get_u8(const link_msg_t *m, int at) { return (at >= 0 && at < m->len) ? m->data[at] : 0; }

uint16_t link_get_u16(const link_msg_t *m, int at) {
    return (uint16_t)(link_get_u8(m, at) | (link_get_u8(m, at + 1) << 8));
}

int16_t link_get_i16(const link_msg_t *m, int at) { return (int16_t)link_get_u16(m, at); }
