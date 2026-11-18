#include "person_detector.h"

#include <esp_heap_caps.h>
#include <esp_log.h>
#include <esp_timer.h>

#include "config.h"
#include "eve_video.h"
#include "pedestrian_detect.hpp"

#define TAG "PersonDetector"

static constexpr int kW = 320, kH = 240;
static constexpr int kPeriodMs = 250;            // 每秒 4 帧：够跟上走路的人，又不占太多算力
static constexpr int kMaxBoxes = 8;

PersonDetector::PersonDetector(EveVideo* camera, Callback on_person) : camera_(camera), on_person_(on_person) {
    pt_init(&track_, CAMERA_HFOV_DEG, kW, CAMERA_MIRROR);
}

void PersonDetector::Start() { xTaskCreatePinnedToCore(TaskEntry, "person", 8192, this, 2, nullptr, 0); }

void PersonDetector::TaskEntry(void* arg) { static_cast<PersonDetector*>(arg)->Loop(); }

void PersonDetector::Loop() {
    auto* rgb = (uint8_t*)heap_caps_malloc(kW * kH * 3, MALLOC_CAP_SPIRAM);
    auto* model = new PedestrianDetect();
    TickType_t wake = xTaskGetTickCount();
    while (true) {
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(kPeriodMs));
        if (!camera_->GrabRgb888(rgb, kW, kH)) continue;
        dl::image::img_t img;
        img.data = rgb;
        img.width = kW;
        img.height = kH;
        img.pix_type = dl::image::DL_IMAGE_PIX_TYPE_RGB888;
        auto& results = model->run(img);
        pt_box_t boxes[kMaxBoxes];
        int n = 0;
        for (const auto& r : results) {
            if (n == kMaxBoxes) break;
            boxes[n++] = {(float)r.box[0], (float)r.box[1], (float)r.box[2], (float)r.box[3], r.score};
        }
        uint32_t now = (uint32_t)(esp_timer_get_time() / 1000);
        bool changed = pt_update(&track_, boxes, n, kH, now);
        if (changed) ESP_LOGI(TAG, "%s", track_.present ? "看到人了" : "人走了");
        if (changed || track_.present) on_person_(track_.present, track_.az, track_.el, track_.size);
    }
}
