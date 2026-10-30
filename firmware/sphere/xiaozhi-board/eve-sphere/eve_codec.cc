#include "eve_codec.h"

#include <algorithm>
#include <cmath>
#include <cstring>

#include <esp_heap_caps.h>
#include <esp_log.h>
#include <esp_rom_gpio.h>
#if __has_include(<hal/i2s_periph.h>)
#include <hal/i2s_periph.h>                 // ESP-IDF 6 把外设信号表挪到了 hal/
#else
#include <soc/i2s_periph.h>
#endif

#define TAG "EveCodec"

// 8 段的中心频率（低音 → 高音）
static const float kBandHz[EveCodec::kBands] = {60, 150, 300, 600, 1200, 2400, 4800, 9000};

// 碗沿板上 4 颗麦克风的方位（0° = 底座正前方，往右为正），顺序就是交给 doa 的顺序：
// 数据线 0 左（45° 那颗，右后）、数据线 0 右（315°，右前）、数据线 1 左（225°，左前）、数据线 1 右（135°，左后）
static const float kMicAz[DOA_MICS] = {135.0f, 45.0f, -45.0f, -135.0f};
static constexpr float kMicRadius = 0.0793f;               // 麦克风离中心 79.3 mm（hardware/rim-board）
static constexpr size_t kRefRing = 24000 / 2;               // 参考声最多存 0.5 秒

static uint8_t to_level(float rms) {
    // 按分贝换算：-50 dBFS 以下算 0，0 dBFS 算 255
    if (rms < 1.0f) return 0;
    float db = 20.0f * log10f(rms / 32768.0f);
    float v = (db + 50.0f) / 50.0f;
    if (v < 0) v = 0;
    if (v > 1) v = 1;
    return (uint8_t)(v * 255.0f);
}

static i2s_std_config_t std_config(int rate, gpio_num_t bclk, gpio_num_t ws, gpio_num_t dout, gpio_num_t din) {
    i2s_std_config_t cfg = {};
    cfg.clk_cfg.sample_rate_hz = (uint32_t)rate;
    cfg.clk_cfg.clk_src = I2S_CLK_SRC_DEFAULT;
    cfg.clk_cfg.mclk_multiple = I2S_MCLK_MULTIPLE_256;
    // ICS-43434：每个声道 32 位一格（数据是前 24 位），左右两颗麦克风各占一格。喇叭也用同样的格式
    cfg.slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO);
    cfg.gpio_cfg.mclk = I2S_GPIO_UNUSED;
    cfg.gpio_cfg.bclk = bclk;
    cfg.gpio_cfg.ws = ws;
    cfg.gpio_cfg.dout = dout;
    cfg.gpio_cfg.din = din;
    return cfg;
}

EveCodec::EveCodec(int sample_rate, gpio_num_t bclk, gpio_num_t ws, gpio_num_t dout, gpio_num_t din0, gpio_num_t din1) {
    duplex_ = true;
    input_sample_rate_ = sample_rate;
    output_sample_rate_ = sample_rate;          // 麦克风和喇叭共用一对时钟，采样率只能一样
    input_channels_ = 3;                        // 右前麦克风、左前麦克风、参考
    input_reference_ = true;
    output_channels_ = 1;

    // I2S0：主机，送时钟、喇叭数据，收麦克风数据线 0
    i2s_chan_config_t c0 = I2S_CHANNEL_DEFAULT_CONFIG(XIAOZHI_I2S_PORT(0), I2S_ROLE_MASTER);
    c0.dma_desc_num = AUDIO_CODEC_DMA_DESC_NUM;
    c0.dma_frame_num = AUDIO_CODEC_DMA_FRAME_NUM;
    c0.auto_clear_after_cb = true;
    ESP_ERROR_CHECK(i2s_new_channel(&c0, &tx_handle_, &rx_handle_));
    i2s_std_config_t s0 = std_config(sample_rate, bclk, ws, dout, din0);
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(tx_handle_, &s0));
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx_handle_, &s0));

    // I2S1：从机，只收麦克风数据线 1。时钟脚不让驱动去配（它会把脚改成「只输入」，把 I2S0 送出的时钟关掉），
    // 而是在下面把同两个脚的输入接到 I2S1 的时钟输入上：脚还是 I2S0 在输出，I2S1 跟着听
    i2s_chan_config_t c1 = I2S_CHANNEL_DEFAULT_CONFIG(XIAOZHI_I2S_PORT(1), I2S_ROLE_SLAVE);
    c1.dma_desc_num = AUDIO_CODEC_DMA_DESC_NUM;
    c1.dma_frame_num = AUDIO_CODEC_DMA_FRAME_NUM;
    ESP_ERROR_CHECK(i2s_new_channel(&c1, nullptr, &rx2_handle_));
    i2s_std_config_t s1 = std_config(sample_rate, GPIO_NUM_NC, GPIO_NUM_NC, GPIO_NUM_NC, din1);
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx2_handle_, &s1));
    gpio_input_enable(bclk);
    gpio_input_enable(ws);
    esp_rom_gpio_connect_in_signal(bclk, i2s_periph_signal[1].s_rx_bck_sig, false);
    esp_rom_gpio_connect_in_signal(ws, i2s_periph_signal[1].s_rx_ws_sig, false);

    ref_ring_.assign(kRefRing, 0);
    doa_ = (doa_t*)heap_caps_malloc(sizeof(doa_t), MALLOC_CAP_SPIRAM);
    doa_init(doa_, (float)sample_rate, kMicAz, kMicRadius);
    ESP_LOGI(TAG, "4 颗麦克风 + 喇叭：%d Hz", sample_rate);
}

EveCodec::~EveCodec() {
    if (input_enabled_) {
        i2s_channel_disable(rx_handle_);
        i2s_channel_disable(rx2_handle_);
    }
    if (output_enabled_) i2s_channel_disable(tx_handle_);
    i2s_del_channel(rx2_handle_);
    heap_caps_free(doa_);
}

void EveCodec::EnableInput(bool enable) {
    std::lock_guard<std::mutex> lock(io_mutex_);
    if (enable == input_enabled_) return;
    if (enable) {
        ESP_ERROR_CHECK(i2s_channel_enable(rx2_handle_));    // 从机先准备好，再让主机出时钟
        ESP_ERROR_CHECK(i2s_channel_enable(rx_handle_));
    } else {
        ESP_ERROR_CHECK(i2s_channel_disable(rx_handle_));
        ESP_ERROR_CHECK(i2s_channel_disable(rx2_handle_));
    }
    AudioCodec::EnableInput(enable);
}

void EveCodec::EnableOutput(bool enable) {
    std::lock_guard<std::mutex> lock(io_mutex_);
    if (enable == output_enabled_) return;
    if (enable) {
        ESP_ERROR_CHECK(i2s_channel_enable(tx_handle_));
    } else {
        ESP_ERROR_CHECK(i2s_channel_disable(tx_handle_));
        std::lock_guard<std::mutex> rl(ref_mutex_);
        ref_count_ = 0;
    }
    AudioCodec::EnableOutput(enable);
}

static inline int16_t mic16(int32_t v) {
    v >>= 12;                                   // 和小智自带的 NoAudioCodec 一样的增益
    return (int16_t)(v > INT16_MAX ? INT16_MAX : v < -INT16_MAX ? -INT16_MAX : v);
}

int EveCodec::Read(int16_t* dest, int samples) {
    const int frames = samples / input_channels_;
    std::vector<int32_t> a(frames * 2), b(frames * 2);
    size_t got_a = 0, got_b = 0;
    if (i2s_channel_read(rx_handle_, a.data(), a.size() * sizeof(int32_t), &got_a, 200) != ESP_OK) return 0;
    if (i2s_channel_read(rx2_handle_, b.data(), b.size() * sizeof(int32_t), &got_b, 200) != ESP_OK) return 0;
    const int n = (int)std::min(got_a, got_b) / (int)(2 * sizeof(int32_t));

    std::vector<int16_t> four(n * DOA_MICS);
    {
        std::lock_guard<std::mutex> rl(ref_mutex_);
        for (int f = 0; f < n; f++) {
            int16_t m45 = mic16(a[2 * f]), m315 = mic16(a[2 * f + 1]);
            int16_t m225 = mic16(b[2 * f]), m135 = mic16(b[2 * f + 1]);
            four[f * 4 + 0] = m45;
            four[f * 4 + 1] = m315;
            four[f * 4 + 2] = m225;
            four[f * 4 + 3] = m135;
            dest[f * 3 + 0] = m315;             // 右前
            dest[f * 3 + 1] = m225;             // 左前
            int16_t ref = 0;                    // 参考：同一时刻正在播出去的声音
            if (ref_count_ > 0) {
                ref = ref_ring_[(ref_head_ + ref_ring_.size() - ref_count_) % ref_ring_.size()];
                ref_count_--;
            }
            dest[f * 3 + 2] = ref;
        }
    }
    {
        std::lock_guard<std::mutex> dl(doa_mutex_);
        doa_feed(doa_, four.data(), n);
    }
    return n * input_channels_;
}

int EveCodec::Write(const int16_t* data, int samples) {
    std::vector<int32_t> buf(samples * 2);
    int32_t volume_factor = pow(double(output_volume_) / 100.0, 2) * 65536;
    {
        std::lock_guard<std::mutex> rl(ref_mutex_);
        for (int i = 0; i < samples; i++) {
            int64_t t = int64_t(data[i]) * volume_factor;
            int32_t v = t > INT32_MAX ? INT32_MAX : t < INT32_MIN ? INT32_MIN : (int32_t)t;
            buf[2 * i] = buf[2 * i + 1] = v;    // 左右声道一样（功放把两路混在一起放）
            ref_ring_[ref_head_] = (int16_t)(v >> 16);
            ref_head_ = (ref_head_ + 1) % ref_ring_.size();
            if (ref_count_ < ref_ring_.size()) ref_count_++;
        }
    }
    size_t written = 0;
    ESP_ERROR_CHECK(i2s_channel_write(tx_handle_, buf.data(), buf.size() * sizeof(int32_t), &written, portMAX_DELAY));
    return (int)(written / (2 * sizeof(int32_t)));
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
    AudioCodec::OutputData(data);
}

bool EveCodec::VoiceDirection(int window_ms, float* az_deg, float* conf) {
    std::lock_guard<std::mutex> dl(doa_mutex_);
    return doa_get(doa_, window_ms, az_deg, conf) && *conf >= 0.15f;
}
