#include "pendant_display.h"

#include <cstring>

#include <driver/gpio.h>
#include <driver/ledc.h>
#include <esp_log.h>
#include <esp_timer.h>

#include "application.h"
#include "config.h"

#define TAG "PendantDisplay"

static constexpr int kFrameMs = 33;                  // 30 帧 / 秒

static pd_app_t map_state(DeviceState s, bool thinking) {
    switch (s) {
    case kDeviceStateIdle: return PD_APP_IDLE;
    case kDeviceStateListening: return thinking ? PD_APP_THINKING : PD_APP_LISTENING;
    case kDeviceStateSpeaking: return PD_APP_SPEAKING;
    case kDeviceStateWifiConfiguring: return PD_APP_SETUP;
    case kDeviceStateFatalError: return PD_APP_ERROR;
    default: return PD_APP_STARTING;
    }
}

PendantDisplay::PendantDisplay() {
    mutex_ = xSemaphoreCreateMutex();
    pd_init(&pd_);

    // 灯板电源、给耳机供电：先关，由 pendant_logic 决定
    gpio_config_t io = {};
    io.pin_bit_mask = (1ULL << LED_EN_GPIO) | (1ULL << OTG_EN_GPIO);
    io.mode = GPIO_MODE_OUTPUT;
    gpio_config(&io);
    gpio_set_level(LED_EN_GPIO, 0);
    gpio_set_level(OTG_EN_GPIO, 0);

    // 236 颗灯珠，一根数据线（RMT）
    led_strip_config_t sc = {};
    sc.strip_gpio_num = LED_DATA_GPIO;
    sc.max_leds = PD_TOTAL;
    sc.led_model = LED_MODEL_WS2812;
    led_strip_rmt_config_t rc = {};
    rc.resolution_hz = 10 * 1000 * 1000;
    ESP_ERROR_CHECK(led_strip_new_rmt_device(&sc, &rc, &strip_));

    // 振动马达：LEDC PWM（马达额定 3V，占空比最多 70%）
    ledc_timer_config_t t = {};
    t.speed_mode = LEDC_LOW_SPEED_MODE;
    t.duty_resolution = LEDC_TIMER_10_BIT;
    t.timer_num = LEDC_TIMER_0;
    t.freq_hz = 20000;
    t.clk_cfg = LEDC_AUTO_CLK;
    ledc_timer_config(&t);
    ledc_channel_config_t c = {};
    c.gpio_num = VIB_GPIO;
    c.speed_mode = LEDC_LOW_SPEED_MODE;
    c.channel = LEDC_CHANNEL_0;
    c.timer_sel = LEDC_TIMER_0;
    c.duty = 0;
    ledc_channel_config(&c);

    vib_queue_ = xQueueCreate(4, sizeof(pd_vib_t));
    xTaskCreate(LoopEntry, "pendant_led", 4096, this, 4, nullptr);
    xTaskCreate(VibEntry, "pendant_vib", 2048, this, 3, nullptr);
}

bool PendantDisplay::Lock(int timeout_ms) {
    return xSemaphoreTake(mutex_, timeout_ms ? pdMS_TO_TICKS(timeout_ms) : portMAX_DELAY) == pdTRUE;
}
void PendantDisplay::Unlock() { xSemaphoreGive(mutex_); }

bool PendantDisplay::SetEmotion(const char* emotion) {
    DisplayLockGuard lock(this);
    pd_emotion(&pd_, emotion);
    return true;
}

void PendantDisplay::SetStatus(const char* status) { ESP_LOGI(TAG, "状态：%s", status); }

void PendantDisplay::SetChatMessage(const char* role, const char* content) {
    if (role && strcmp(role, "user") == 0 && content && content[0]) {
        DisplayLockGuard lock(this);
        thinking_ = true;
    }
}

void PendantDisplay::SetTalkLevel(uint8_t level) {
    DisplayLockGuard lock(this);
    pd_talk_level(&pd_, level);
}

void PendantDisplay::WithPendant(const std::function<void(pd_t*)>& fn) {
    DisplayLockGuard lock(this);
    fn(&pd_);
}

void PendantDisplay::LoopEntry(void* arg) { static_cast<PendantDisplay*>(arg)->Loop(); }
void PendantDisplay::VibEntry(void* arg) { static_cast<PendantDisplay*>(arg)->VibLoop(); }

void PendantDisplay::Loop() {
    static uint8_t frame[PD_TOTAL * 3];
    TickType_t wake = xTaskGetTickCount();
    bool led_was_on = false;
    while (true) {
        auto state = Application::GetInstance().GetDeviceState();
        bool led_on, otg;
        pd_vib_t vib;
        {
            DisplayLockGuard lock(this);
            if (state != kDeviceStateListening) thinking_ = false;
            pd_app_state(&pd_, map_state(state, thinking_));
            pd_tick(&pd_, (uint32_t)(esp_timer_get_time() / 1000));
            pd_render(&pd_, frame);
            led_on = pd_.led_on;
            otg = pd_.otg_en;
            vib = pd_pop_vib(&pd_);
        }
        if (vib != PD_VIB_NONE) xQueueSend(vib_queue_, &vib, 0);
        gpio_set_level(LED_EN_GPIO, led_on);
        gpio_set_level(OTG_EN_GPIO, otg);
        if (led_on) {
            if (!led_was_on) vTaskDelay(pdMS_TO_TICKS(5));      // 升压刚开：等电稳了再发数据
            for (int i = 0; i < PD_TOTAL; i++) led_strip_set_pixel(strip_, i, frame[i * 3], frame[i * 3 + 1], frame[i * 3 + 2]);
            led_strip_refresh(strip_);
        }
        led_was_on = led_on;
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(kFrameMs));
    }
}

void PendantDisplay::VibLoop() {
    pd_vib_t v;
    const uint32_t max_duty = (uint32_t)(1023 * VIB_MAX_DUTY);
    while (true) {
        if (xQueueReceive(vib_queue_, &v, portMAX_DELAY) != pdTRUE) continue;
        uint16_t on, off;
        for (int i = 0; pd_vib_step(v, i, &on, &off); i++) {
            ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, max_duty);
            ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
            vTaskDelay(pdMS_TO_TICKS(on));
            ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, 0);
            ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
            if (off) vTaskDelay(pdMS_TO_TICKS(off));
        }
    }
}
