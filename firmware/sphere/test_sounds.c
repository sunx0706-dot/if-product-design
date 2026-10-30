/* 声音生成：不是哑的、不爆音、闹铃会慢慢变大、叮会停 */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "eve_sounds.h"

static float rms(const int16_t *b, int n) {
    double s = 0;
    for (int i = 0; i < n; i++) s += (double)b[i] * b[i];
    return (float)sqrt(s / n);
}

int main(void) {
    static int16_t buf[16000 * 40];
    snd_t s;
    snd_init(&s, 16000);
    snd_fill(&s, SND_ALARM, buf, 16000 * 40);
    float early = rms(buf, 16000 * 3), late = rms(buf + 16000 * 33, 16000 * 3);
    printf("闹铃：开头 %.0f，30 秒后 %.0f\n", early, late);
    assert(early > 300 && late > early * 3);
    snd_fill(&s, SND_CHIME, buf, snd_chime_samples(&s) * 2);
    assert(rms(buf, 1600) > 1000 && rms(buf + snd_chime_samples(&s), 1600) < 50);   /* 叮一声就停 */
    for (int m = SND_WHITE; m <= SND_WAVES; m++) {
        snd_fill(&s, (snd_mode_t)m, buf, 16000 * 20);
        float r = rms(buf, 16000 * 20);
        printf("白噪音 %d：%.0f\n", m, r);
        assert(r > 300 && r < 15000);
    }
    printf("声音生成：全部通过\n");
    return 0;
}
