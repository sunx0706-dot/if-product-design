// 伊芙的「屏幕」：整球 1830 颗灯珠。对小智来说它是一个 Display——
//   小智说「现在是开心」（SetEmotion）→ 交给伊芙的行为逻辑（sphere_logic）挑表情；
//   小智说「用户说完了一句话」（SetChatMessage user）→ 进入「在想」；
// 自己有一个 50 帧 / 秒的任务：读小智的状态、底座串口、声音的音量和频谱，算好每颗灯的颜色推出去。
#ifndef EVE_GLOBE_DISPLAY_H
#define EVE_GLOBE_DISPLAY_H

#include <functional>

#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <freertos/task.h>

#include "device_state.h"
#include "display/display.h"
#include "led_parlio.h"
#include "sphere_logic.h"

class EveCodec;

class GlobeDisplay : public Display {
public:
    explicit GlobeDisplay(EveCodec* codec);
    ~GlobeDisplay() override;

    bool SetEmotion(const char* emotion) override;
    void SetStatus(const char* status) override;
    void SetChatMessage(const char* role, const char* content) override;
    void SetPowerSaveMode(bool on) override;

    // 给 MCP 工具（语音控制）用
    void SetAmbient(bool on, uint8_t r, uint8_t g, uint8_t b, ambient_style_t style);
    void SetMusic(bool on);
    void SetCover(const uint8_t* rgb);           // 放歌 + 专辑封面（24×24 RGB）：整球是封面颜色的海，封面浮在上面转
    void SetBrightness(uint8_t brightness);
    void PowerOff();                              // 关机：放关机动画，放完全黑；碰一下底座指纹区再开机
    void SetPendantFull(bool full);
    void SetPerson(bool present, float az_deg, float el_deg, float size);   // 摄像头找人的结果（左右、上下、远近）
    void WithEve(const std::function<void(eve_t*)>& fn);   // 锁住、直接改伊芙的状态（闹钟、计时器那些用，见 eve_home.cc）

private:
    eve_t eve_;
    SemaphoreHandle_t mutex_;
    LedParlio* leds_ = nullptr;
    EveCodec* codec_;
    uint8_t* frame_ = nullptr;
    TaskHandle_t task_ = nullptr;
    bool thinking_ = false;
    DeviceState last_state_ = kDeviceStateUnknown;
    uint32_t next_voice_ms_ = 0;

    bool Lock(int timeout_ms = 0) override;
    void Unlock() override;
    static void TaskEntry(void* arg);
    static void UartEntry(void* arg);
    void Loop();
    void UartLoop();
};

#endif
