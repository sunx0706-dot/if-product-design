// 摄像头找人：每秒 4 帧左右，取一张 320×240 的小图，用乐鑫 esp-dl 的人形检测模型（pedestrian_detect）找人，
// 交给 person_track（../person_track.c，电脑上测过）变成稳定的「有没有人、在哪个方向」，再告诉伊芙的行为逻辑。
// 全在本地算，画面不出设备。
#ifndef EVE_PERSON_DETECTOR_H
#define EVE_PERSON_DETECTOR_H

#include <functional>

#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

extern "C" {
#include "person_track.h"
}

class EveVideo;

class PersonDetector {
public:
    using Callback = std::function<void(bool present, float az_deg, float el_deg, float size)>;   // size：框高占画面比例（远近）
    PersonDetector(EveVideo* camera, Callback on_person);
    void Start();

private:
    EveVideo* camera_;
    Callback on_person_;
    person_track_t track_;
    static void TaskEntry(void* arg);
    void Loop();
};

#endif
