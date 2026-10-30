// 挂坠的「屏幕」：圆顶 17×17 小点阵 + 23 颗状态灯圈（一串 236 颗 WS2812），外加振动马达。
// 对小智来说它是一个 Display：表情、在听 / 想 / 说都交给 pendant_logic 判断，这里 30 帧 / 秒画出去。
#ifndef EVE_PENDANT_DISPLAY_H
#define EVE_PENDANT_DISPLAY_H

#include <functional>

#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <led_strip.h>

#include "device_state.h"
#include "display/display.h"

extern "C" {
#include "pendant_logic.h"
}

class PendantDisplay : public Display {
public:
    PendantDisplay();
    bool SetEmotion(const char* emotion) override;
    void SetStatus(const char* status) override;
    void SetChatMessage(const char* role, const char* content) override;
    void WithPendant(const std::function<void(pd_t*)>& fn);   // 锁住、直接改挂坠的状态
    void SetTalkLevel(uint8_t level);

private:
    pd_t pd_;
    SemaphoreHandle_t mutex_;
    led_strip_handle_t strip_ = nullptr;
    bool thinking_ = false;

    bool Lock(int timeout_ms = 0) override;
    void Unlock() override;
    void Loop();
    void VibLoop();
    static void LoopEntry(void* arg);
    static void VibEntry(void* arg);
    QueueHandle_t vib_queue_;
};

#endif
