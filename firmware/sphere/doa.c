#include "doa.h"

#include <math.h>
#include <string.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define SOUND_SPEED 343.0f
#define SPEECH_RATIO 4.0f          /* 能量比背景大 4 倍（6 dB）才算有人说话 */
#define MIN_ENERGY 4.0f            /* 太安静的不算（每个采样平均平方） */
#define MIN_BLOCKS 3               /* 至少有这么多块说话才给结果 */

static const int PAIR_I[6] = {0, 0, 0, 1, 1, 2};
static const int PAIR_J[6] = {1, 2, 3, 2, 3, 3};

void doa_init(doa_t *d, float fs, const float mic_az_deg[DOA_MICS], float radius_m) {
    memset(d, 0, sizeof(*d));
    d->fs = fs;
    float max_d = 0;
    for (int m = 0; m < DOA_MICS; m++) {
        float a = mic_az_deg[m] * (float)M_PI / 180.0f;
        d->mic_x[m] = radius_m * sinf(a);
        d->mic_y[m] = radius_m * cosf(a);
    }
    for (int p = 0; p < 6; p++) {
        float dx = d->mic_x[PAIR_I[p]] - d->mic_x[PAIR_J[p]], dy = d->mic_y[PAIR_I[p]] - d->mic_y[PAIR_J[p]];
        float dist = sqrtf(dx * dx + dy * dy);
        if (dist > max_d) max_d = dist;
    }
    d->lag = (int)ceilf(max_d / SOUND_SPEED * fs) + 1;
    if (d->lag > DOA_MAX_LAG) d->lag = DOA_MAX_LAG;
    /* 声音从方向 u 来：麦克风 m 早听到 (p_m·u)/c 秒。第 i、j 两颗的互相关峰值在 (p_i·u − p_j·u)/c × fs 个采样处 */
    for (int k = 0; k < DOA_DIRS; k++) {
        float a = (k * 360.0f / DOA_DIRS - 180.0f) * (float)M_PI / 180.0f;
        float ux = sinf(a), uy = cosf(a);
        for (int p = 0; p < 6; p++) {
            int i = PAIR_I[p], j = PAIR_J[p];
            d->tau[k][p] = ((d->mic_x[i] - d->mic_x[j]) * ux + (d->mic_y[i] - d->mic_y[j]) * uy) / SOUND_SPEED * fs;
        }
    }
    d->noise = -1;
}

static void process_block(doa_t *d) {
    static float x[DOA_MICS][DOA_BLOCK];
    float energy[DOA_MICS], total = 0;
    for (int m = 0; m < DOA_MICS; m++) {
        /* 预加重：压低低频（风扇、电机的嗡嗡声），让互相关的峰更尖 */
        float prev = d->prev[m], e = 0;
        for (int n = 0; n < DOA_BLOCK; n++) {
            float v = (float)d->buf[m][n];
            x[m][n] = v - 0.95f * prev;
            prev = v;
            e += x[m][n] * x[m][n];
        }
        d->prev[m] = prev;
        energy[m] = e;
        total += e;
    }
    float mean = total / (DOA_MICS * DOA_BLOCK);
    d->blocks++;
    /* 背景噪声：往下立刻跟，往上每块只涨 1%（约 2 秒翻倍），说话时不会被拉上去 */
    if (d->noise < 0 || mean < d->noise) d->noise = mean;
    else d->noise *= 1.01f;
    if (mean < MIN_ENERGY || mean < d->noise * SPEECH_RATIO) return;

    float r[6][2 * DOA_MAX_LAG + 1];
    int L = d->lag;
    for (int p = 0; p < 6; p++) {
        int i = PAIR_I[p], j = PAIR_J[p];
        float norm = sqrtf(energy[i] * energy[j]) + 1e-9f;
        for (int l = -L; l <= L; l++) {
            float s = 0;
            int n0 = l < 0 ? -l : 0, n1 = l > 0 ? DOA_BLOCK - l : DOA_BLOCK;
            for (int n = n0; n < n1; n++) s += x[i][n] * x[j][n + l];
            r[p][l + L] = s / norm;
        }
    }
    int slot = d->hist_head;
    d->hist[slot].block = d->blocks;
    for (int k = 0; k < DOA_DIRS; k++) {
        float sum = 0;
        for (int p = 0; p < 6; p++) {
            float t = d->tau[k][p] + L;                     /* 延迟不是整数：在相邻两个整数延迟之间插值 */
            int t0 = (int)floorf(t);
            float f = t - t0;
            if (t0 < 0) { t0 = 0; f = 0; }
            if (t0 >= 2 * L) { t0 = 2 * L - 1; f = 1; }
            sum += r[p][t0] * (1 - f) + r[p][t0 + 1] * f;
        }
        d->hist[slot].map[k] = sum;
    }
    d->hist_head = (d->hist_head + 1) % DOA_HISTORY;
    if (d->hist_n < DOA_HISTORY) d->hist_n++;
}

void doa_feed(doa_t *d, const int16_t *in, int frames) {
    for (int f = 0; f < frames; f++) {
        for (int m = 0; m < DOA_MICS; m++) d->buf[m][d->fill] = in[f * DOA_MICS + m];
        if (++d->fill == DOA_BLOCK) {
            process_block(d);
            d->fill = 0;
        }
    }
}

int doa_get(const doa_t *d, int window_ms, float *az_deg, float *conf) {
    uint32_t span = (uint32_t)(window_ms / 1000.0f * d->fs / DOA_BLOCK + 0.5f);
    float acc[DOA_DIRS] = {0};
    int count = 0;
    for (int h = 0; h < d->hist_n; h++) {
        int slot = (d->hist_head - 1 - h + DOA_HISTORY) % DOA_HISTORY;
        if (d->blocks - d->hist[slot].block >= span) break;
        for (int k = 0; k < DOA_DIRS; k++) acc[k] += d->hist[slot].map[k];
        count++;
    }
    if (count < MIN_BLOCKS) return 0;
    int best = 0;
    float mean = 0;
    for (int k = 0; k < DOA_DIRS; k++) {
        mean += acc[k];
        if (acc[k] > acc[best]) best = k;
    }
    mean /= DOA_DIRS;
    /* 峰值两边拟合一条抛物线，方向细到 1° 左右 */
    float a = acc[(best + DOA_DIRS - 1) % DOA_DIRS], b = acc[best], c = acc[(best + 1) % DOA_DIRS];
    float den = a - 2 * b + c, off = den < 0 ? 0.5f * (a - c) / den : 0;
    float az = (best + off) * 360.0f / DOA_DIRS - 180.0f;
    while (az > 180) az -= 360;
    while (az <= -180) az += 360;
    *az_deg = az;
    *conf = (b - mean) / (6.0f * count);                 /* 平均到每对麦克风、每块：峰比平均高多少相关 */
    if (*conf < 0) *conf = 0;
    if (*conf > 1) *conf = 1;
    return 1;
}
