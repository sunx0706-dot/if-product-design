#include "globe_display.h"

#include <cstring>

#include <driver/gpio.h>
#include <driver/uart.h>
#include <esp_heap_caps.h>
#include <esp_log.h>
#include <esp_timer.h>

#include "application.h"
#include "config.h"
#include "eve_codec.h"

#define TAG "GlobeDisplay"

static constexpr int kFrameMs = 20;                 // 50 帧 / 秒

static eve_app_t map_state(DeviceState s, bool thinking) {
    switch (s) {
    case kDeviceStateIdle: return EVE_APP_IDLE;
    case kDeviceStateListening: return thinking ? EVE_APP_THINKING : EVE_APP_LISTENING;
    case kDeviceStateSpeaking: return EVE_APP_SPEAKING;
    case kDeviceStateWifiConfiguring: return EVE_APP_SETUP;
    case kDeviceStateFatalError: return EVE_APP_ERROR;
    default: return EVE_APP_STARTING;              // 开机、连网、激活、升级
    }
}

GlobeDisplay::GlobeDisplay(EveCodec* codec) : codec_(codec) {
    mutex_ = xSemaphoreCreateMutex();
    eve_init(&eve_, (uint32_t)esp_timer_get_time());

    // 灯珠电源开关：先断开，由行为逻辑决定什么时候通电
    gpio_config_t io = {};
    io.pin_bit_mask = (1ULL << LED_PWR_FRONT_GPIO) | (1ULL << LED_PWR_BACK_GPIO);
    io.mode = GPIO_MODE_OUTPUT;
    gpio_config(&io);
    gpio_set_level(LED_PWR_FRONT_GPIO, 0);
    gpio_set_level(LED_PWR_BACK_GPIO, 0);

    // 6 路灯珠：第 p 片的 A 路、B 路（顺序和 globe_render 的输出一样）
    const gpio_num_t gpios[LedParlio::kStrands] = {LED_GPIO_0, LED_GPIO_1, LED_GPIO_2, LED_GPIO_3, LED_GPIO_4, LED_GPIO_5};
    int lens[LedParlio::kStrands];
    for (int s = 0; s < LedParlio::kStrands; s++) lens[s] = GLOBE_STRAND_LEN(s);
    leds_ = new LedParlio(gpios, lens);
    frame_ = (uint8_t*)heap_caps_calloc(1, GLOBE_TOTAL * 3, MALLOC_CAP_INTERNAL);

    // 底座串口
    uart_config_t uc = {};
    uc.baud_rate = LINK_BAUD;
    uc.data_bits = UART_DATA_8_BITS;
    uc.parity = UART_PARITY_DISABLE;
    uc.stop_bits = UART_STOP_BITS_1;
    uc.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
    uc.source_clk = UART_SCLK_DEFAULT;
    ESP_ERROR_CHECK(uart_driver_install(BASE_UART_NUM, 512, 512, 0, nullptr, 0));
    ESP_ERROR_CHECK(uart_param_config(BASE_UART_NUM, &uc));
    ESP_ERROR_CHECK(uart_set_pin(BASE_UART_NUM, BASE_UART_TX, BASE_UART_RX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));

    xTaskCreatePinnedToCore(TaskEntry, "globe", 6144, this, 4, &task_, 1);
    xTaskCreate(UartEntry, "base_link", 3072, this, 5, nullptr);
}

GlobeDisplay::~GlobeDisplay() {
    if (task_) vTaskDelete(task_);
    delete leds_;
    heap_caps_free(frame_);
    vSemaphoreDelete(mutex_);
}

bool GlobeDisplay::Lock(int timeout_ms) {
    return xSemaphoreTake(mutex_, timeout_ms ? pdMS_TO_TICKS(timeout_ms) : portMAX_DELAY) == pdTRUE;
}

void GlobeDisplay::Unlock() { xSemaphoreGive(mutex_); }

bool GlobeDisplay::SetEmotion(const char* emotion) {
    DisplayLockGuard lock(this);
    return eve_emotion(&eve_, emotion) >= 0;
}

void GlobeDisplay::SetStatus(const char* status) { ESP_LOGI(TAG, "状态：%s", status); }

void GlobeDisplay::SetChatMessage(const char* role, const char* content) {
    if (role && strcmp(role, "user") == 0 && content && content[0]) {
        DisplayLockGuard lock(this);
        thinking_ = true;                           // 用户的话已经听完、转成文字了：在等大脑回话
    }
}

void GlobeDisplay::SetPowerSaveMode(bool on) {
    if (!on) {
        DisplayLockGuard lock(this);
        eve_touch(&eve_);
    }
}

void GlobeDisplay::SetAmbient(bool on, uint8_t r, uint8_t g, uint8_t b, ambient_style_t style) {
    DisplayLockGuard lock(this);
    eve_ambient(&eve_, on, r, g, b, style);
}

void GlobeDisplay::PowerOff() {
    DisplayLockGuard lock(this);
    eve_shutdown(&eve_);
}

void GlobeDisplay::SetMusic(bool on) {
    DisplayLockGuard lock(this);
    eve_music(&eve_, on);
}

void GlobeDisplay::SetCover(const uint8_t* rgb) {
    DisplayLockGuard lock(this);
    eve_cover(&eve_, rgb);
}

void GlobeDisplay::SetBrightness(uint8_t brightness) {
    DisplayLockGuard lock(this);
    eve_.globe.brightness = brightness;
}

void GlobeDisplay::SetPendantFull(bool full) {
    DisplayLockGuard lock(this);
    eve_pendant_full(&eve_, full);
}

void GlobeDisplay::SetPerson(bool present, float az_deg, float el_deg, float size) {
    DisplayLockGuard lock(this);
    eve_person(&eve_, present, az_deg, el_deg, size);
}

void GlobeDisplay::WithEve(const std::function<void(eve_t*)>& fn) {
    DisplayLockGuard lock(this);
    fn(&eve_);
}

void GlobeDisplay::TaskEntry(void* arg) { static_cast<GlobeDisplay*>(arg)->Loop(); }
void GlobeDisplay::UartEntry(void* arg) { static_cast<GlobeDisplay*>(arg)->UartLoop(); }

void GlobeDisplay::Loop() {
    TickType_t wake = xTaskGetTickCount();
    uint8_t frame[LINK_MAX_FRAME];
    uint8_t bands[EveCodec::kBands];
    bool front = false, back = false;
    while (true) {
        auto state = Application::GetInstance().GetDeviceState();
        uint32_t now_ms = (uint32_t)(esp_timer_get_time() / 1000);
        // 声音从哪来：刚被叫醒（唤醒词刚说完）时看最近 1.5 秒；在听你说话时每 0.6 秒看一次最近 0.6 秒
        float voice_az = 0, voice_conf = 0;
        bool voice = false;
        if (state == kDeviceStateListening && last_state_ != kDeviceStateListening) {
            voice = codec_->VoiceDirection(1500, &voice_az, &voice_conf);
            next_voice_ms_ = now_ms + 600;
        } else if (state == kDeviceStateListening && (int32_t)(now_ms - next_voice_ms_) >= 0) {
            voice = codec_->VoiceDirection(600, &voice_az, &voice_conf);
            next_voice_ms_ = now_ms + 600;
        }
        last_state_ = state;
        {
            DisplayLockGuard lock(this);
            if (voice) eve_voice(&eve_, voice_az);
            if (state != kDeviceStateListening) thinking_ = false;
            eve_app_state(&eve_, map_state(state, thinking_));
            eve_talk_level(&eve_, codec_->level());
            if (eve_.music) {
                codec_->bands(bands);
                eve_music_levels(&eve_, bands);
            }
            eve_tick(&eve_, (uint32_t)(esp_timer_get_time() / 1000));
            eve_render(&eve_, frame_);
            front = eve_.led_front_on;
            back = eve_.led_back_on;
            int n;
            while ((n = eve_pop_tx(&eve_, frame)) > 0) uart_write_bytes(BASE_UART_NUM, frame, n);
        }
        gpio_set_level(LED_PWR_FRONT_GPIO, front);
        gpio_set_level(LED_PWR_BACK_GPIO, back);
        leds_->Show(frame_);
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(kFrameMs));
    }
}

void GlobeDisplay::UartLoop() {
    uint8_t buf[64];
    while (true) {
        int n = uart_read_bytes(BASE_UART_NUM, buf, sizeof(buf), pdMS_TO_TICKS(20));
        if (n > 0) {
            DisplayLockGuard lock(this);
            for (int i = 0; i < n; i++) eve_rx_byte(&eve_, buf[i]);
        }
    }
}
