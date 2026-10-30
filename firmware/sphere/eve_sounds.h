/*
 * 球里自己生成的声音（不用联网、不占存储）：闹铃、「叮」、睡前白噪音。
 *   闹铃：轻柔的上行三音和弦（像风铃），一开始很小声，30 秒里慢慢变大；
 *   叮：计时器到了、专注换段，一声干净的铃音；
 *   白噪音：白噪音 / 雨声（噪音 + 零星雨滴）/ 海浪（低沉的噪音一涨一落，约 9 秒一个浪）。
 * 用法：snd_t s; snd_init(&s, 16000); 每次要 n 个采样就 snd_fill(&s, 模式, 缓冲, n)。
 */
#ifndef EVE_SOUNDS_H
#define EVE_SOUNDS_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum { SND_ALARM, SND_CHIME, SND_WHITE, SND_RAIN, SND_WAVES } snd_mode_t;

typedef struct {
    int rate;
    uint32_t n;                 /* 这个模式放了多少采样（换模式从头开始） */
    snd_mode_t mode;
    uint32_t rng;
    float lp, lp2, brown;       /* 滤波器状态 */
    float drop_env, drop_freq, drop_phase;
} snd_t;

void snd_init(snd_t *s, int sample_rate);
void snd_fill(snd_t *s, snd_mode_t mode, int16_t *out, int n);
int snd_chime_samples(const snd_t *s);   /* 一声「叮」多长（采样数） */

#ifdef __cplusplus
}
#endif

#endif
