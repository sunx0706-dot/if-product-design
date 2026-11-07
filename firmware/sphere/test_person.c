/* 摄像头找人测试 */
#include <assert.h>
#include <math.h>
#include <stdio.h>

#include "person_track.h"

#define W 320
#define H 240

static pt_box_t box_at(float cx, float h, float score) {
    pt_box_t b = {cx - h * 0.2f, H / 2 - h / 2, cx + h * 0.2f, H / 2 + h / 2, score};
    return b;
}

int main(void) {
    person_track_t t;
    pt_init(&t, 70.0f, W, 0);
    uint32_t now = 0;

    /* 一帧误检不算有人 */
    pt_box_t b = box_at(160, 120, 0.8f);
    assert(!pt_update(&t, &b, 1, H, now += 200) && !t.present);
    assert(!pt_update(&t, 0, 0, H, now += 200));
    now += 2000;
    assert(!pt_update(&t, 0, 0, H, now));
    assert(!t.present);

    /* 分数太低的不算 */
    b = box_at(160, 120, 0.3f);
    pt_update(&t, &b, 1, H, now += 200);
    pt_update(&t, &b, 1, H, now += 200);
    assert(!t.present);

    /* 连续两帧：有人，正中间 = 0° */
    b = box_at(160, 120, 0.8f);
    pt_update(&t, &b, 1, H, now += 200);
    assert(pt_update(&t, &b, 1, H, now += 200) && t.present);
    assert(fabsf(t.az) < 0.5f);

    /* 人慢慢走到画面最右边 = 半个视角（35°），往右为正；方向平滑地跟过去 */
    for (float x = 160; x <= W; x += 20) {
        b = box_at(x, 120, 0.9f);
        pt_update(&t, &b, 1, H, now += 200);
    }
    for (int i = 0; i < 6; i++) pt_update(&t, &b, 1, H, now += 200);
    assert(fabsf(t.az - 35.0f) < 1.0f);

    /* 漏检一两帧不丢 */
    pt_update(&t, 0, 0, H, now += 200);
    pt_update(&t, 0, 0, H, now += 200);
    assert(t.present);

    /* 两个人：继续跟着原来那个（右边），不跳到更大的左边那个 */
    pt_box_t two[2] = {box_at(W, 100, 0.9f), box_at(40, 200, 0.9f)};
    for (int i = 0; i < 5; i++) pt_update(&t, two, 2, H, now += 200);
    assert(t.az > 30.0f);

    /* 人走了：1.5 秒以后才算走 */
    pt_update(&t, 0, 0, H, now += 1000);
    assert(t.present);
    assert(pt_update(&t, 0, 0, H, now += 1000) && !t.present);

    /* 新来两个人：挑大的（离得近的），在左边 */
    pt_box_t two2[2] = {box_at(260, 60, 0.9f), box_at(60, 180, 0.9f)};
    pt_update(&t, two2, 2, H, now += 200);
    pt_update(&t, two2, 2, H, now += 200);
    assert(t.present && t.az < -10.0f);
    assert(fabsf(t.size - 0.75f) < 0.01f);

    /* 摄像头装反：左右颠倒 */
    pt_init(&t, 70.0f, W, 1);
    b = box_at(W, 120, 0.9f);
    for (int i = 0; i < 8; i++) pt_update(&t, &b, 1, H, now += 200);
    assert(t.present && fabsf(t.az + 35.0f) < 1.0f);

    /* 上下：人脸在画面上半部 → 往上为正；在下半部 → 负（眼睛据此往上 / 往下看） */
    pt_init(&t, 70.0f, W, 0);
    pt_box_t hi = {W / 2 - 30, 0, W / 2 + 30, H / 2, 0.9f}, lo = {W / 2 - 30, H * 0.75f, W / 2 + 30, H, 0.9f};
    for (int i = 0; i < 8; i++) pt_update(&t, &hi, 1, H, now += 200);
    assert(t.present && t.el > 15.0f && t.el < 35.0f);
    for (int i = 0; i < 8; i++) pt_update(&t, &lo, 1, H, now += 200);
    assert(t.el < -5.0f);

    printf("摄像头找人：全部通过\n");
    return 0;
}
