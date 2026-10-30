#include "eve_sounds.h"

#include <math.h>

#define PI 3.14159265f

void snd_init(snd_t *s, int sample_rate) {
    s->rate = sample_rate;
    s->n = 0;
    s->mode = SND_CHIME;
    s->rng = 0x12345678u;
    s->lp = s->lp2 = s->brown = 0;
    s->drop_env = s->drop_freq = s->drop_phase = 0;
}

static float noise(snd_t *s) {                 /* -1 … 1 */
    s->rng ^= s->rng << 13; s->rng ^= s->rng >> 17; s->rng ^= s->rng << 5;
    return (float)(s->rng & 0xFFFF) / 32768.0f - 1.0f;
}

/* 一个铃音：基音 + 两个泛音，快起慢落 */
static float bell(float t, float f, float decay) {
    if (t < 0) return 0;
    float env = (1 - expf(-t * 400)) * expf(-t * decay);
    return env * (sinf(2 * PI * f * t) + 0.35f * sinf(2 * PI * f * 2.76f * t) + 0.15f * sinf(2 * PI * f * 5.4f * t)) / 1.5f;
}

int snd_chime_samples(const snd_t *s) { return s->rate * 3 / 2; }

void snd_fill(snd_t *s, snd_mode_t mode, int16_t *out, int n) {
    if (mode != s->mode) { s->mode = mode; s->n = 0; }
    for (int i = 0; i < n; i++, s->n++) {
        float t = (float)s->n / s->rate, v = 0;
        switch (mode) {
        case SND_CHIME:
            v = 0.5f * bell(t, 1318.5f, 5.0f);                             /* E6，1.5 秒内收干净 */
            break;
        case SND_ALARM: {
            /* 每 2.4 秒一轮：C6 – E6 – G6 上行，30 秒里音量从 15% 慢慢到 80% */
            float cyc = fmodf(t, 2.4f);
            v = bell(cyc, 1046.5f, 2.2f) + bell(cyc - 0.22f, 1318.5f, 2.2f) + bell(cyc - 0.44f, 1568.0f, 2.2f);
            v *= (0.15f + 0.65f * fminf(t / 30.0f, 1.0f)) * 0.45f;
            break;
        }
        case SND_WHITE:
            s->lp += 0.35f * (noise(s) - s->lp);                           /* 去掉一点刺耳的高频 */
            v = 0.22f * s->lp;
            break;
        case SND_RAIN: {
            s->lp += 0.25f * (noise(s) - s->lp);
            v = 0.16f * s->lp;
            if (s->drop_env < 0.01f && noise(s) > 0.9993f) {               /* 零星的雨滴 */
                s->drop_env = 0.3f + 0.3f * (noise(s) + 1);
                s->drop_freq = 1800 + 1500 * (noise(s) + 1);
                s->drop_phase = 0;
            }
            s->drop_phase += 2 * PI * s->drop_freq / s->rate;
            s->drop_freq *= 0.9995f;
            v += 0.12f * s->drop_env * sinf(s->drop_phase);
            s->drop_env *= 0.9985f;
            break;
        }
        case SND_WAVES: {
            s->brown = 0.995f * s->brown + 0.05f * noise(s);                /* 低沉的「棕噪音」 */
            s->lp2 += 0.08f * (noise(s) - s->lp2);
            float swell = 0.5f - 0.5f * cosf(2 * PI * t / 9.0f);           /* 9 秒一个浪 */
            v = 0.9f * s->brown + 0.25f * s->lp2 * swell * swell;
            v *= 0.25f + 0.75f * swell;
            break;
        }
        }
        if (v > 1) v = 1;
        if (v < -1) v = -1;
        out[i] = (int16_t)(v * 30000);
    }
}
