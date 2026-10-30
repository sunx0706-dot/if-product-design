#include "linux/videodev2.h"   // 要在小智的 esp_video.h 之前（它自己也定义了几个同名常量）

#include "eve_video.h"

#include <sys/ioctl.h>

#include <esp_log.h>

#define TAG "EveVideo"

static inline uint8_t clamp8(int v) { return (uint8_t)(v < 0 ? 0 : v > 255 ? 255 : v); }

static inline void yuv_to_rgb(int y, int u, int v, uint8_t* o) {
    int c = y - 16, d = u - 128, e = v - 128;
    o[0] = clamp8((298 * c + 409 * e + 128) >> 8);
    o[1] = clamp8((298 * c - 100 * d - 208 * e + 128) >> 8);
    o[2] = clamp8((298 * c + 516 * d + 128) >> 8);
}

bool EveVideo::GrabRgb888(uint8_t* out, int out_w, int out_h) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (!streaming_on_ || video_fd_ < 0) return false;

    struct v4l2_buffer buf = {};
    buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    buf.memory = V4L2_MEMORY_MMAP;
    if (ioctl(video_fd_, VIDIOC_DQBUF, &buf) != 0) {
        ESP_LOGW(TAG, "取帧失败");
        return false;
    }
    const uint8_t* src = (const uint8_t*)mmap_buffers_[buf.index].start;
#ifdef CONFIG_XIAOZHI_ENABLE_ROTATE_CAMERA_IMAGE
    const int sw = sensor_width_, sh = sensor_height_;
#else
    const int sw = frame_.width, sh = frame_.height;
#endif
    bool ok = true;
    for (int y = 0; y < out_h && ok; y++) {
        const int sy = y * sh / out_h;
        for (int x = 0; x < out_w; x++) {
            const int sx = x * sw / out_w;                      // 最近邻缩小，找人够用
            uint8_t* o = out + (y * out_w + x) * 3;
            switch (sensor_format_) {
                case V4L2_PIX_FMT_RGB565:
                case V4L2_PIX_FMT_RGB565X: {
                    const uint8_t* p = src + (sy * sw + sx) * 2;
                    uint16_t v = p[0] | (p[1] << 8);
#ifdef CONFIG_XIAOZHI_ENABLE_CAMERA_ENDIANNESS_SWAP
                    v = __builtin_bswap16(v);
#endif
                    if (sensor_format_ == V4L2_PIX_FMT_RGB565X) v = __builtin_bswap16(v);
                    o[0] = (v >> 8) & 0xF8;
                    o[1] = (v >> 3) & 0xFC;
                    o[2] = (v << 3) & 0xF8;
                    break;
                }
                case V4L2_PIX_FMT_RGB24: {
                    const uint8_t* p = src + (sy * sw + sx) * 3;
                    o[0] = p[0];
                    o[1] = p[1];
                    o[2] = p[2];
                    break;
                }
                case V4L2_PIX_FMT_YUYV:
                case V4L2_PIX_FMT_YUV422P: {                    // YUV422P 在 esp_video 里其实是 YUYV 排列
                    const uint8_t* p = src + (sy * sw + (sx & ~1)) * 2;
                    yuv_to_rgb(p[(sx & 1) ? 2 : 0], p[1], p[3], o);
                    break;
                }
                case V4L2_PIX_FMT_UYVY: {
                    const uint8_t* p = src + (sy * sw + (sx & ~1)) * 2;
                    yuv_to_rgb(p[(sx & 1) ? 3 : 1], p[0], p[2], o);
                    break;
                }
                case V4L2_PIX_FMT_GREY: {
                    o[0] = o[1] = o[2] = src[sy * sw + sx];
                    break;
                }
                default:
                    ESP_LOGW(TAG, "不支持的画面格式 0x%08lx", (unsigned long)sensor_format_);
                    ok = false;
                    break;
            }
            if (!ok) break;
        }
    }
    if (ioctl(video_fd_, VIDIOC_QBUF, &buf) != 0) ESP_LOGW(TAG, "还帧失败");
    return ok;
}
