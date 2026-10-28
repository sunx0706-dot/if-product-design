#include "led_parlio.h"

#include <cstring>

#include <esp_heap_caps.h>
#include <esp_log.h>

#define TAG "LedParlio"

static constexpr uint32_t kClockHz = 2400000;       // 2.4 MHz：3 个节拍一位
static constexpr size_t kResetSamples = 720;        // 300 µs 低电平：让灯珠把数据锁存

LedParlio::LedParlio(const gpio_num_t gpios[kStrands], const int lens[kStrands]) {
    for (int i = 0; i < kStrands; i++) {
        lens_[i] = lens[i];
        if (lens[i] > max_len_) max_len_ = lens[i];
    }
    samples_ = (size_t)max_len_ * 24 * 3 + kResetSamples;
    buf_ = (uint8_t*)heap_caps_aligned_calloc(64, 1, samples_, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    assert(buf_);

    parlio_tx_unit_config_t cfg = {};
    cfg.clk_src = PARLIO_CLK_SRC_DEFAULT;
    cfg.clk_in_gpio_num = GPIO_NUM_NC;
    cfg.output_clk_freq_hz = kClockHz;
    cfg.data_width = 8;
    for (int i = 0; i < PARLIO_TX_UNIT_MAX_DATA_WIDTH; i++) cfg.data_gpio_nums[i] = GPIO_NUM_NC;
    for (int i = 0; i < kStrands; i++) cfg.data_gpio_nums[i] = gpios[i];
    cfg.clk_out_gpio_num = GPIO_NUM_NC;
    cfg.valid_gpio_num = GPIO_NUM_NC;
    cfg.trans_queue_depth = 2;
    cfg.max_transfer_size = samples_;
    cfg.sample_edge = PARLIO_SAMPLE_EDGE_POS;
    cfg.bit_pack_order = PARLIO_BIT_PACK_ORDER_LSB;
    ESP_ERROR_CHECK(parlio_new_tx_unit(&cfg, &unit_));
    ESP_ERROR_CHECK(parlio_tx_unit_enable(unit_));
    ESP_LOGI(TAG, "6 路灯珠：最长 %d 颗，一帧 %u 字节", max_len_, (unsigned)samples_);
}

LedParlio::~LedParlio() {
    if (unit_) {
        parlio_tx_unit_wait_all_done(unit_, -1);
        parlio_tx_unit_disable(unit_);
        parlio_del_tx_unit(unit_);
    }
    heap_caps_free(buf_);
}

void LedParlio::Show(const uint8_t* rgb) {
    parlio_tx_unit_wait_all_done(unit_, -1);         // 上一帧还在发：等它发完再改缓冲区
    const uint8_t* start[kStrands];
    const uint8_t* p = rgb;
    for (int s = 0; s < kStrands; s++) {
        start[s] = p;
        p += lens_[s] * 3;
    }
    uint8_t* out = buf_;
    for (int i = 0; i < max_len_; i++) {
        uint8_t present = 0;                          // 这一颗在哪几路上有（各路长度不一样）
        uint8_t grb[kStrands][3];
        for (int s = 0; s < kStrands; s++) {
            if (i < lens_[s]) {
                present |= 1u << s;
                const uint8_t* c = start[s] + i * 3;
                grb[s][0] = c[1];                     // WS2812 的顺序是 G、R、B
                grb[s][1] = c[0];
                grb[s][2] = c[2];
            }
        }
        for (int byte = 0; byte < 3; byte++)
            for (int bit = 7; bit >= 0; bit--) {
                uint8_t ones = 0;
                for (int s = 0; s < kStrands; s++)
                    if ((present >> s & 1) && (grb[s][byte] >> bit & 1)) ones |= 1u << s;
                *out++ = present;                     // 高
                *out++ = ones;                        // 1 还是高，0 已经低了
                *out++ = 0;                           // 低
            }
    }
    memset(out, 0, kResetSamples);
    parlio_transmit_config_t tc = {};
    tc.idle_value = 0;
    ESP_ERROR_CHECK(parlio_tx_unit_transmit(unit_, buf_, samples_ * 8, &tc));
}
