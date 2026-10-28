// 声音：麦克风和喇叭共用一对 I2S 时钟（小智自带的 NoAudioCodecDuplex），
// 另外在「要播出去的声音」上量两样东西给灯光用：音量（说话时嘴跟着动）、8 段频谱（放歌时整球跟着流）。
#ifndef EVE_CODEC_H
#define EVE_CODEC_H

#include <atomic>
#include <cstdint>
#include <vector>

#include "audio/codecs/no_audio_codec.h"

class EveCodec : public NoAudioCodecDuplex {
public:
    using NoAudioCodecDuplex::NoAudioCodecDuplex;
    static constexpr int kBands = 8;

    void OutputData(std::vector<int16_t>& data) override;

    uint8_t level() const { return level_.load(); }               // 0–255
    void bands(uint8_t out[kBands]) const {
        for (int i = 0; i < kBands; i++) out[i] = bands_[i].load();
    }

private:
    std::atomic<uint8_t> level_{0};
    std::atomic<uint8_t> bands_[kBands] = {};
};

#endif
