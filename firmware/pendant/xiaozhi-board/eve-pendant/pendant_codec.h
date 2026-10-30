// 挂坠的声音：平时是自带的 2 颗 I2S 麦克风 + 小喇叭（一组 I2S 时钟收发）；
// 插上 USB-C 数字耳机（TUSB320 报「要我们供电」）时，S3 当 USB 主机，声音改走耳机（USB Audio Class），耳机上有麦克风也用它的。
// 耳机一般只支持 48 kHz：小智这边是 16 kHz，播放时 ×3 插值，录音时 ÷3 平均。
// USB 主机用的是乐鑫的 usb_host_uac 组件（idf_component.yml 里加 espressif/usb_host_uac），接口按组件版本核对。
#ifndef EVE_PENDANT_CODEC_H
#define EVE_PENDANT_CODEC_H

#include <atomic>
#include <mutex>
#include <vector>

#include "codecs/no_audio_codec.h"

class PendantCodec : public NoAudioCodecDuplex {
public:
    PendantCodec();
    void SetEarphone(bool attached);                 // TUSB320 的 ID 变了
    bool earphone_ready() const { return spk_ != nullptr; }
    uint8_t level() const { return level_.load(); } // 正在播的音量 0–255（说话时灯圈跟着）

protected:
    int Read(int16_t* dest, int samples) override;
    int Write(const int16_t* data, int samples) override;

private:
    std::mutex mutex_;
    void* spk_ = nullptr;                            // uac_host_device_handle_t
    void* mic_ = nullptr;
    bool host_installed_ = false;
    std::atomic<uint8_t> level_{0};
    std::vector<int16_t> up_, down_;

    void InstallHost();
    static void DriverEvent(uint8_t addr, uint8_t iface, int event, void* arg);
    static void DeviceEvent(void* handle, int event, void* arg);
};

#endif
