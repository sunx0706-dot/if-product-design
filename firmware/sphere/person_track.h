/* 摄像头找人：把每一帧的人形检测框，变成稳定的「有没有人、在哪个方向」。
 *
 * - 连续 2 帧（1 秒内）看到才算「有人」，1.5 秒看不到才算「人走了」——不会因为一帧误检就醒、一帧漏检就丢。
 * - 好几个人时：已经在看某个人，就继续跟离他最近的那个框；刚看到人时，挑最大（离得最近）的。
 * - 方向按镜头视角换算（往右为正），再平滑一下，眼睛不会抖。
 * 不碰硬件，电脑上 make test。
 */
#ifndef EVE_PERSON_TRACK_H
#define EVE_PERSON_TRACK_H

#include <stdint.h>

#define PT_MIN_SCORE 0.5f
#define PT_CONFIRM_HITS 2
#define PT_CONFIRM_MS 1000
#define PT_LOST_MS 1500
#define PT_SAME_DEG 15.0f         /* 和上一帧差这么多以内算同一个人 */

typedef struct {
    float x1, y1, x2, y2;          /* 像素，左上角 → 右下角 */
    float score;                   /* 0–1 */
} pt_box_t;

typedef struct {
    float tan_half;                /* tan(水平视角 / 2) */
    int width;
    int mirror;                    /* 摄像头装反（画面左右颠倒）时设 1 */
    int present;
    float az;                      /* 人的方向（度），相对摄像头正前方，往右为正 */
    float el;                      /* 人脸的高低（度），相对摄像头正前方，往上为正（取框顶往下 18% 处，大约是脸） */
    float size;                    /* 框的高度占画面的比例（越大越近） */
    int hits;
    uint32_t first_hit, last_hit;
} person_track_t;

void pt_init(person_track_t *t, float hfov_deg, int width, int mirror);
/* 每处理完一帧调一次（没检测到人也要调，boxes 传 NULL、n 传 0）。返回 1 表示「有没有人」变了 */
int pt_update(person_track_t *t, const pt_box_t *boxes, int n, int height, uint32_t now_ms);

#endif
