/* 声源方向测试：在电脑上模拟「一个人从某个方向说话」，4 颗麦克风各自听到带不同延迟的声音，看算出的方向对不对。 */
#define _DEFAULT_SOURCE
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#include "doa.h"

#define FS 24000.0f
#define R 0.0793f                        /* 麦克风离中心 79.3 mm（hardware/rim-board） */
/* 碗沿板上 4 颗麦克风的方位（0° = 正前方，往右为正）和声道顺序，和 eve_codec 交给 doa 的顺序一样：
 * 数据线 0 左 = 45° 那颗（右后）、数据线 0 右 = 315°（右前）、数据线 1 左 = 225°（左前）、数据线 1 右 = 135°（左后） */
static const float MIC_AZ[DOA_MICS] = {135.0f, 45.0f, -45.0f, -135.0f};

static unsigned rng = 1;
static float noise(void) {
    rng = rng * 1103515245u + 12345u;
    return ((rng >> 8) & 0xFFFF) / 32768.0f - 1.0f;
}

/* 带分数延迟取样：窗口 sinc 插值 */
static float frac_sample(const float *s, int len, float t) {
    int c = (int)floorf(t);
    float acc = 0;
    for (int k = c - 24; k <= c + 24; k++) {
        if (k < 0 || k >= len) continue;
        float x = t - k;
        float sinc = fabsf(x) < 1e-6f ? 1.0f : sinf((float)M_PI * x) / ((float)M_PI * x);
        float w = 0.5f + 0.5f * cosf((float)M_PI * x / 25.0f);
        acc += s[k] * sinc * w;
    }
    return acc;
}

/* 模拟一段：声源从 src_az 方向说 seconds 秒（带一点低通，像人声），每颗麦克风再加独立的底噪 */
static void simulate_echo(doa_t *d, float src_az, float seconds, float level, float noise_level,
                          float echo_az, float echo_gain, float echo_ms);
static void simulate(doa_t *d, float src_az, float seconds, float level, float noise_level) {
    simulate_echo(d, src_az, seconds, level, noise_level, 0, 0, 0);
}

/* 同上，再加一路墙壁反射：从 echo_az 方向、晚 echo_ms 毫秒、强度 echo_gain 倍 */
static void simulate_echo(doa_t *d, float src_az, float seconds, float level, float noise_level,
                          float echo_az, float echo_gain, float echo_ms) {
    int n = (int)(seconds * FS);
    float *s = malloc(sizeof(float) * (n + 64));
    float lp = 0;
    for (int i = 0; i < n + 64; i++) {
        lp += 0.35f * (noise() - lp);                     /* 约 2 kHz 的一阶低通 */
        s[i] = lp * level;
    }
    float adv[DOA_MICS], eadv[DOA_MICS];
    for (int m = 0; m < DOA_MICS; m++) {
        float ma = MIC_AZ[m] * (float)M_PI / 180.0f;
        float a = src_az * (float)M_PI / 180.0f, b = echo_az * (float)M_PI / 180.0f;
        adv[m] = (R * sinf(ma) * sinf(a) + R * cosf(ma) * cosf(a)) / 343.0f * FS;   /* 早听到几个采样 */
        eadv[m] = (R * sinf(ma) * sinf(b) + R * cosf(ma) * cosf(b)) / 343.0f * FS - echo_ms * FS / 1000.0f;
    }
    int16_t frame[DOA_MICS];
    for (int i = 0; i < n; i++) {
        for (int m = 0; m < DOA_MICS; m++) {
            float v = frac_sample(s, n + 64, 32 + i + adv[m]) + noise() * noise_level;
            if (echo_gain > 0) v += echo_gain * frac_sample(s, n + 64, 32 + i + eadv[m]);
            frame[m] = (int16_t)fmaxf(-32767, fminf(32767, v));
        }
        doa_feed(d, frame, 1);
    }
    free(s);
}

static float ang_diff(float a, float b) {
    float x = fmodf(a - b + 540.0f, 360.0f) - 180.0f;
    return fabsf(x);
}

int main(void) {
    static doa_t d;
    float az, conf;
    float worst = 0;

    /* 安静：不给结果 */
    doa_init(&d, FS, MIC_AZ, R);
    simulate(&d, 0, 1.0f, 0, 30);
    assert(!doa_get(&d, 1500, &az, &conf));

    /* 一圈不同方向，信噪比约 20 dB */
    for (int src = -170; src <= 180; src += 10) {
        doa_init(&d, FS, MIC_AZ, R);
        simulate(&d, 0, 0.5f, 0, 30);                     /* 先有一段安静，让它记住背景噪声 */
        simulate(&d, (float)src, 0.6f, 3000, 300);
        assert(doa_get(&d, 1000, &az, &conf));
        float e = ang_diff(az, (float)src);
        if (e > worst) worst = e;
        if (e > 10.0f || conf < 0.15f) {
            printf("方向 %d° 算成 %.1f°（把握 %.2f）\n", src, az, conf);
            return 1;
        }
    }
    printf("一圈 36 个方向，最大误差 %.1f°\n", worst);

    /* 先有人在右边说话，过了 2 秒又在左后方说：只看最近 1 秒，结果是新的那个方向 */
    doa_init(&d, FS, MIC_AZ, R);
    simulate(&d, 0, 0.5f, 0, 30);
    simulate(&d, 60, 0.6f, 3000, 300);
    simulate(&d, 0, 1.5f, 0, 30);
    simulate(&d, -120, 0.6f, 3000, 300);
    assert(doa_get(&d, 1000, &az, &conf) && ang_diff(az, -120) < 10.0f);

    /* 嘈杂（信噪比约 6 dB）也大致对 */
    doa_init(&d, FS, MIC_AZ, R);
    simulate(&d, 0, 0.5f, 0, 600);
    simulate(&d, 100, 0.8f, 3000, 1500);
    assert(doa_get(&d, 1000, &az, &conf) && ang_diff(az, 100) < 15.0f);

    /* 有墙壁反射：从反方向晚 3 ms、一半强度回来，主方向还是对的 */
    doa_init(&d, FS, MIC_AZ, R);
    simulate(&d, 0, 0.5f, 0, 30);
    simulate_echo(&d, 30, 0.8f, 3000, 300, -150, 0.5f, 3.0f);
    assert(doa_get(&d, 1000, &az, &conf) && ang_diff(az, 30) < 15.0f);
    printf("有反射时：%.1f°（应为 30°）\n", az);

    printf("声源方向：全部通过\n");
    return 0;
}
