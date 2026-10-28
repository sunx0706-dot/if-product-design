/* 声源方向：碗沿上 4 颗麦克风听出「声音从哪个方向来」。
 *
 * 做法（SRP，「转向响应功率」）：每 512 个采样（24 kHz 下约 21 ms）算一次 6 对麦克风之间的互相关，
 * 然后对 72 个候选方向（每 5°）把「如果声音从这个方向来，每对麦克风应该差几个采样」处的相关值加起来，
 * 加起来最大的方向就是声源方向。只统计有人说话的时间段（比背景噪声大 6 dB 以上）。
 *
 * 角度：底座坐标，0° = 底座正前方（挂坠那一面），往右为正，-180–180。和底座 TURN_TO 用的角度是同一套。
 * 不碰硬件，电脑上 make test。
 */
#ifndef EVE_DOA_H
#define EVE_DOA_H

#include <stdint.h>

#define DOA_MICS 4
#define DOA_BLOCK 512             /* 一块多少个采样 */
#define DOA_DIRS 72               /* 候选方向：每 5° 一个 */
#define DOA_HISTORY 96            /* 记住最近多少块（24 kHz 下约 2 秒） */
#define DOA_MAX_LAG 16            /* 互相关最多算到前后多少个采样（够 Ø16 cm、48 kHz 以内） */

typedef struct {
    float fs;
    float mic_x[DOA_MICS], mic_y[DOA_MICS];          /* 麦克风位置（米）：x 往右、y 往前 */
    int lag;                                         /* 实际用到的最大延迟（采样） */
    float tau[DOA_DIRS][6];                          /* 每个方向、每对麦克风应差的采样数 */
    int16_t buf[DOA_MICS][DOA_BLOCK];
    int fill;
    float prev[DOA_MICS];                            /* 预加重滤波的上一个采样 */
    float noise;                                     /* 背景噪声能量（慢慢跟着走） */
    uint32_t blocks;                                 /* 一共处理了多少块 */
    struct { uint32_t block; float map[DOA_DIRS]; } hist[DOA_HISTORY];
    int hist_n, hist_head;
} doa_t;

/* mic_az_deg：每颗麦克风的方位（同上面的角度约定），radius_m：麦克风离中心多远 */
void doa_init(doa_t *d, float fs, const float mic_az_deg[DOA_MICS], float radius_m);

/* 喂声音：4 路交错（第 0–3 路一组），frames 组 */
void doa_feed(doa_t *d, const int16_t *interleaved, int frames);

/* 最近 window_ms 毫秒里有人说话的那些块，合起来算方向。
 * 有结果返回 1，*az_deg 是方向，*conf 是把握（0–1，0.15 以上比较可靠）；说话太少返回 0。 */
int doa_get(const doa_t *d, int window_ms, float *az_deg, float *conf);

#endif
