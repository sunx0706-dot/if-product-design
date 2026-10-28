// 摄像头：在小智自带的 EspVideo（拍照、看图回答问题）上加一个「取一帧小图」给找人用。
// 需要 EspVideo 的内部成员是 protected（install.sh 会把 esp_video.h 里那一处 private 改成 protected）。
#ifndef EVE_VIDEO_H
#define EVE_VIDEO_H

#include <mutex>

#include "esp_video.h"

class EveVideo : public EspVideo {
public:
    explicit EveVideo(const esp_video_init_config_t& config) : EspVideo(config) {}

    // 拍照（小智看图回答问题用）和找人取帧不能同时取同一个摄像头，用一把锁排队
    bool Capture() override {
        std::lock_guard<std::mutex> lock(mutex_);
        return EspVideo::Capture();
    }

    // 取最新一帧，缩成 out_w × out_h 的 RGB888（每像素 3 字节）
    bool GrabRgb888(uint8_t* out, int out_w, int out_h);

private:
    std::mutex mutex_;
};

#endif
