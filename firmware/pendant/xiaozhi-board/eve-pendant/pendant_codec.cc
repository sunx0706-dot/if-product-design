#include "pendant_codec.h"

#include <cmath>
#include <cstdlib>

#include <esp_log.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <usb/uac_host.h>
#include <usb/usb_host.h>

#include "config.h"

#define TAG "PendantCodec"

static constexpr int kUsbRate = 48000;
static constexpr int kRatio = kUsbRate / AUDIO_OUTPUT_SAMPLE_RATE;   // 3

PendantCodec::PendantCodec()
    : NoAudioCodecDuplex(AUDIO_INPUT_SAMPLE_RATE, AUDIO_OUTPUT_SAMPLE_RATE, AUDIO_I2S_GPIO_BCLK, AUDIO_I2S_GPIO_WS,
                         AUDIO_I2S_GPIO_DOUT, AUDIO_I2S_GPIO_DIN) {}

// ---------- USB 主机 ----------

static void usb_lib_task(void*) {
    while (true) {
        uint32_t flags;
        usb_host_lib_handle_events(portMAX_DELAY, &flags);
    }
}

void PendantCodec::InstallHost() {
    if (host_installed_) return;
    usb_host_config_t hc = {};
    hc.intr_flags = ESP_INTR_FLAG_LEVEL1;
    ESP_ERROR_CHECK(usb_host_install(&hc));                 // 这之后 USB 口从「下载 / 日志」换成主机（拔掉耳机重启后恢复）
    xTaskCreate(usb_lib_task, "usb_lib", 4096, nullptr, 5, nullptr);
    uac_host_driver_config_t uc = {};
    uc.create_background_task = true;
    uc.task_priority = 5;
    uc.stack_size = 4096;
    uc.core_id = 0;
    uc.callback = [](uint8_t addr, uint8_t iface, const uac_host_driver_event_t event, void* arg) {
        PendantCodec::DriverEvent(addr, iface, (int)event, arg);
    };
    uc.callback_arg = this;
    ESP_ERROR_CHECK(uac_host_install(&uc));
    host_installed_ = true;
}

void PendantCodec::DriverEvent(uint8_t addr, uint8_t iface, int event, void* arg) {
    auto* self = static_cast<PendantCodec*>(arg);
    bool tx = event == UAC_HOST_DRIVER_EVENT_TX_CONNECTED, rx = event == UAC_HOST_DRIVER_EVENT_RX_CONNECTED;
    if (!tx && !rx) return;
    uac_host_device_config_t dc = {};
    dc.addr = addr;
    dc.iface_num = iface;
    dc.buffer_size = 9600;
    dc.buffer_threshold = 4800;
    dc.callback = [](uac_host_device_handle_t h, const uac_host_device_event_t e, void* a) { PendantCodec::DeviceEvent(h, (int)e, a); };
    dc.callback_arg = self;
    uac_host_device_handle_t h = nullptr;
    if (uac_host_device_open(&dc, &h) != ESP_OK) return;
    uac_host_stream_config_t sc = {};
    sc.channels = tx ? 2 : 1;
    sc.bit_resolution = 16;
    sc.sample_freq = kUsbRate;
    if (uac_host_device_start(h, &sc) != ESP_OK) { uac_host_device_close(h); return; }
    std::lock_guard<std::mutex> lock(self->mutex_);
    (tx ? self->spk_ : self->mic_) = h;
    ESP_LOGI(TAG, "耳机%s接好了", tx ? "（听）" : "（麦克风）");
}

void PendantCodec::DeviceEvent(void* handle, int event, void* arg) {
    auto* self = static_cast<PendantCodec*>(arg);
    if (event != UAC_HOST_DRIVER_EVENT_DISCONNECTED && event != UAC_HOST_DEVICE_EVENT_TRANSFER_ERROR) return;
    std::lock_guard<std::mutex> lock(self->mutex_);
    if (self->spk_ == handle) self->spk_ = nullptr;
    if (self->mic_ == handle) self->mic_ = nullptr;
    uac_host_device_close((uac_host_device_handle_t)handle);
}

void PendantCodec::SetEarphone(bool attached) {
    if (attached) InstallHost();                             // 拔掉时 USB 设备自己断开（DeviceEvent）
    gpio_set_level(AUDIO_AMP_SD_GPIO, attached ? 0 : 1);      // 插着耳机：喇叭关
}

// ---------- 收发 ----------

int PendantCodec::Write(const int16_t* data, int samples) {
    int64_t sum = 0;
    for (int i = 0; i < samples; i++) sum += std::abs(data[i]);
    level_.store((uint8_t)std::min<int64_t>(255, samples ? sum / samples / 32 : 0));
    void* spk;
    { std::lock_guard<std::mutex> lock(mutex_); spk = spk_; }
    if (!spk) return NoAudioCodecDuplex::Write(data, samples);
    // 16 kHz 单声道 → 48 kHz 立体声：每个点和下一个点之间插两个，左右一样
    up_.resize((size_t)samples * kRatio * 2);
    for (int i = 0; i < samples; i++) {
        int a = data[i], b = i + 1 < samples ? data[i + 1] : data[i];
        for (int k = 0; k < kRatio; k++) {
            int16_t v = (int16_t)(a + (b - a) * k / kRatio);
            up_[(i * kRatio + k) * 2] = up_[(i * kRatio + k) * 2 + 1] = v;
        }
    }
    uac_host_device_write((uac_host_device_handle_t)spk, (uint8_t*)up_.data(), up_.size() * sizeof(int16_t), pdMS_TO_TICKS(200));
    return samples;
}

int PendantCodec::Read(int16_t* dest, int samples) {
    void* mic;
    { std::lock_guard<std::mutex> lock(mutex_); mic = mic_; }
    if (!mic) return NoAudioCodecDuplex::Read(dest, samples);
    down_.resize((size_t)samples * kRatio);
    uint32_t got = 0;
    uac_host_device_read((uac_host_device_handle_t)mic, (uint8_t*)down_.data(), down_.size() * sizeof(int16_t), &got, pdMS_TO_TICKS(200));
    int n = (int)(got / sizeof(int16_t) / kRatio);
    for (int i = 0; i < n; i++) {
        int s = 0;
        for (int k = 0; k < kRatio; k++) s += down_[i * kRatio + k];
        dest[i] = (int16_t)(s / kRatio);
    }
    for (int i = n; i < samples; i++) dest[i] = 0;
    return samples;
}
