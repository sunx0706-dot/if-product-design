// 声音：碗沿上 4 颗 I2S 数字麦克风 + 底座的喇叭功放，全部经滑环，P4 是时钟主机。
//
//   I2S0（主机）：送出 BCLK / WS 时钟，喇叭数据（DOUT），麦克风数据线 0（DIN，左 = 45° 那颗、右 = 315° 那颗）
//   I2S1（从机）：跟着同一对时钟，收麦克风数据线 1（DIN2，左 = 225° 那颗、右 = 135° 那颗）
//
// 交给小智的是 3 路：右前、左前两颗麦克风 + 一路「参考」（正在播出去的声音，给回声消除用：
// IF 自己说话时也能听见你插话）。4 颗麦克风的声音另外交给 doa（声源方向）。
// 另外在要播出去的声音上量两样东西给灯光用：音量（说话时嘴跟着动）、8 段频谱（放歌时整球跟着流）。
#ifndef EVE_CODEC_H
#define EVE_CODEC_H

#include <atomic>
#include <cstdint>
#include <mutex>
#include <vector>

#include <driver/gpio.h>

#include "audio_codec.h"

extern "C" {
#include "doa.h"
}

class EveCodec : public AudioCodec {
public:
    static constexpr int kBands = 8;

    EveCodec(int sample_rate, gpio_num_t bclk, gpio_num_t ws, gpio_num_t dout, gpio_num_t din0, gpio_num_t din1);
    ~EveCodec() override;

    void OutputData(std::vector<int16_t>& data) override;
    void EnableInput(bool enable) override;
    void EnableOutput(bool enable) override;

    uint8_t level() const { return level_.load(); }               // 0–255
    void bands(uint8_t out[kBands]) const {
        for (int i = 0; i < kBands; i++) out[i] = bands_[i].load();
    }
    // 最近 window_ms 毫秒里说话声从哪来（底座坐标，度）；有把握的结果返回 true
    bool VoiceDirection(int window_ms, float* az_deg, float* conf);

protected:
    int Read(int16_t* dest, int samples) override;
    int Write(const int16_t* data, int samples) override;

private:
    i2s_chan_handle_t rx2_handle_ = nullptr;                     // I2S1 从机：麦克风数据线 1
    std::mutex io_mutex_;
    std::atomic<uint8_t> level_{0};
    std::atomic<uint8_t> bands_[kBands] = {};

    // 回声消除用的参考：Write 写进来，Read 按同样的速度取走
    std::mutex ref_mutex_;
    std::vector<int16_t> ref_ring_;
    size_t ref_head_ = 0, ref_count_ = 0;

    std::mutex doa_mutex_;
    doa_t* doa_ = nullptr;
};

#endif
