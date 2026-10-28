#include "eve_codec.h"

#include <cmath>

// 8 段的中心频率（低音 → 高音）
static const float kBandHz[EveCodec::kBands] = {60, 150, 300, 600, 1200, 2400, 4800, 9000};

static uint8_t to_level(float rms) {
    // 按分贝换算：-50 dBFS 以下算 0，0 dBFS 算 255
    if (rms < 1.0f) return 0;
    float db = 20.0f * log10f(rms / 32768.0f);
    float v = (db + 50.0f) / 50.0f;
    if (v < 0) v = 0;
    if (v > 1) v = 1;
    return (uint8_t)(v * 255.0f);
}

void EveCodec::OutputData(std::vector<int16_t>& data) {
    if (!data.empty()) {
        double sum = 0;
        for (int16_t s : data) sum += (double)s * s;
        level_.store(to_level((float)sqrt(sum / data.size())));
        // 每段用 Goertzel 算一个频率的强度（比整段 FFT 省得多，灯光够用）
        const float fs = (float)output_sample_rate();
        const size_t n = data.size() < 512 ? data.size() : 512;
        for (int b = 0; b < kBands; b++) {
            float w = 2.0f * (float)M_PI * kBandHz[b] / fs;
            float coeff = 2.0f * cosf(w), s1 = 0, s2 = 0;
            for (size_t i = 0; i < n; i++) {
                float s0 = data[i] + coeff * s1 - s2;
                s2 = s1;
                s1 = s0;
            }
            float power = s1 * s1 + s2 * s2 - coeff * s1 * s2;
            bands_[b].store(to_level(sqrtf(fmaxf(power, 0.0f)) / (n / 2.0f)));
        }
    }
    NoAudioCodecDuplex::OutputData(data);
}
