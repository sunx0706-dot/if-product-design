// 6 路灯珠一起推：用 P4 的并行输出（PARLIO），一个字节的 6 位就是 6 根数据线，同时发。
// WS2812 每一位 = 3 个 2.4 MHz 的节拍：1 = 高高低，0 = 高低低（高 417 ns / 833 ns，周期 1.25 µs）。
// 最长的一路 322 颗 × 24 位 × 3 = 23184 个节拍 ≈ 9.7 ms，再加 300 µs 的复位低电平，一帧约 10 ms。
#ifndef EVE_LED_PARLIO_H
#define EVE_LED_PARLIO_H

#include <cstddef>
#include <cstdint>

#include <driver/gpio.h>
#include <driver/parlio_tx.h>

class LedParlio {
public:
    static constexpr int kStrands = 6;
    // gpios：6 根数据线；lens：每一路有几颗灯
    LedParlio(const gpio_num_t gpios[kStrands], const int lens[kStrands]);
    ~LedParlio();
    // rgb：所有灯的颜色，按「第 0 路、第 1 路……」顺序首尾相接，每颗 3 字节 RGB（和 globe_render 的输出一样）
    void Show(const uint8_t* rgb);

private:
    parlio_tx_unit_handle_t unit_ = nullptr;
    uint8_t* buf_ = nullptr;
    size_t samples_ = 0;
    int lens_[kStrands];
    int max_len_ = 0;
};

#endif
