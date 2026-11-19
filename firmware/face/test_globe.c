/* 在电脑上测试球面层：make test */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "globe.h"

static uint8_t out[GLOBE_TOTAL * 3];

static int lit(int k) { return out[k * 3] || out[k * 3 + 1] || out[k * 3 + 2]; }

static void run(globe_t *g, int ms, const uint8_t *levels) {
    for (int t = 0; t < ms; t += 20) {
        if (levels) globe_music_levels(g, levels);
        globe_tick(g, 20);
    }
    globe_render(g, out);
}

int main(void) {
    globe_t g;
    globe_init(&g, 7);
    assert(GLOBE_TOTAL == 1830);

    /* 摄像头方向：正前方、两只眼睛中间 */
    float cp = cosf(GLOBE_CAMERA_POLAR_DEG * 3.14159265f / 180), sp = sinf(GLOBE_CAMERA_POLAR_DEG * 3.14159265f / 180);

    /* 醒着、没放歌：只有正前方表情区域里有亮的，球的其他地方全黑；摄像头（两眼之间）不被眼睛盖住 */
    run(&g, 200, NULL);
    int n_lit = 0;
    for (int k = 0; k < GLOBE_TOTAL; k++) {
        const globe_led_info_t *L = &GLOBE_LEDS[k];
        if (!lit(k)) continue;
        n_lit++;
        assert(L->front < GLOBE_FACE_HALF_DEG);
        assert(L->z > 0);
        float cam = acosf(L->y * cp + L->z * sp) * 180 / 3.14159265f;
        assert(cam > 4.0f);
    }
    assert(n_lit > 80 && n_lit < 400);
    assert(globe_power_mw(out) <= GLOBE_CAP_FACE_MW);
    printf("醒着：%d 颗亮，%u mW\n", n_lit, globe_power_mw(out));

    /* 睡着：全黑 */
    globe_wake(&g, 0);
    run(&g, 400, NULL);
    for (int k = 0; k < GLOBE_TOTAL; k++) assert(!lit(k));

    /* 氛围灯：整球都亮（包括背面），功耗不超过 11 W */
    globe_set_mode(&g, GLOBE_AMBIENT);
    globe_set_ambient(&g, 255, 140, 60, AMBIENT_SOLID);
    run(&g, 1000, NULL);
    int back = 0;
    for (int k = 0; k < GLOBE_TOTAL; k++) back += lit(k) && GLOBE_LEDS[k].z < -0.5f;
    assert(back > 200);
    assert(globe_power_mw(out) <= GLOBE_CAP_SCENE_MW);
    printf("氛围灯：%u mW\n", globe_power_mw(out));

    /* 放歌时叫它：表情区域中间不再有音乐的光，眼睛的颜色避开安全色 */
    uint8_t loud[GLOBE_BANDS] = {255, 230, 200, 180, 160, 140, 120, 100};
    globe_set_mode(&g, GLOBE_MUSIC);
    run(&g, 1000, loud);
    int music_front = 0;
    for (int k = 0; k < GLOBE_TOTAL; k++) music_front += lit(k) && GLOBE_LEDS[k].front < 20;
    assert(music_front > 5);                       /* 没叫它时，前面也在流 */
    globe_wake(&g, 1);
    face_set(&g.face, FACE_LISTENING);
    run(&g, 1000, loud);
    for (int k = 0; k < GLOBE_TOTAL; k++) {
        const globe_led_info_t *L = &GLOBE_LEDS[k];
        uint8_t *p = &out[k * 3];
        if (L->front < GLOBE_FACE_HALF_DEG - 10 && (p[0] || p[1] || p[2])) {
            /* 亮的只能是眼睛，而且不是红 / 琥珀 / 粉红：红色不能是最强的那个颜色 */
            assert(!(p[0] > p[1] + 20 && p[0] > p[2] + 20));
        }
    }
    assert(globe_power_mw(out) <= GLOBE_CAP_SCENE_MW);

    /* 安全表情（静音）在放歌时也保持自己的红色 */
    face_set(&g.face, FACE_MUTE);
    run(&g, 200, loud);
    int red = 0;
    for (int k = 0; k < GLOBE_TOTAL; k++) {
        uint8_t *p = &out[k * 3];
        if (GLOBE_LEDS[k].front < 20 && p[0] > p[1] + 20 && p[0] > p[2] + 20) red++;
    }
    assert(red > 3);

    /* 眼睛颜色：安全色附近的色相被挪开，其他不变 */
    assert(globe_eye_hue(200) == 200);
    assert(globe_eye_hue(40) == 72 && globe_eye_hue(340) == 306 && globe_eye_hue(10) == 72);

    /* 开机动画：先全黑；光从碗沿流进来时下半球亮、眼睛还没出来；聚成光点时只有正前方亮；放完就是平静的眼睛 */
    {
        static globe_t b;
        globe_init(&b, 7);
        globe_boot(&b);
        uint32_t t = 0;
        int lit_low = 0, lit_far = 0, lit_front = 0;
        while (t < GLOBE_BOOT_MS + 400) {
            globe_tick(&b, 20);
            t += 20;
            globe_render(&b, out);
            int lit = 0;
            for (int k = 0; k < GLOBE_TOTAL; k++) {
                int on = out[k * 3] | out[k * 3 + 1] | out[k * 3 + 2];
                lit += on != 0;
                if (t == 1700 && on && GLOBE_LEDS[k].polar > GLOBE_FACE_POLAR_DEG + 10) lit_low++;
                if (t == 2600 && on && GLOBE_LEDS[k].front > 20) lit_far++;
                if (t == 2600 && on && GLOBE_LEDS[k].front < 8) lit_front++;
            }
            if (t <= GLOBE_BOOT_POUR_MS) assert(lit == 0);
        }
        assert(lit_low > 20 && lit_far == 0 && lit_front > 3);
        assert(!b.booting && b.eyes == 1.0f && b.face.current == FACE_CALM);
        assert(globe_power_mw(out) <= GLOBE_CAP_FACE_MW);
    }

    /* 休息：不是全黑，眼睛暗暗地亮着、慢慢呼吸；功耗比醒着小得多 */
    {
        static globe_t r;
        globe_init(&r, 3);
        globe_wake(&r, 1);
        for (int k = 0; k < 50; k++) globe_tick(&r, 20);
        globe_render(&r, out);
        uint32_t awake_mw = globe_power_mw(out);
        face_set(&r.face, FACE_SLEEPING);
        globe_rest(&r, 1);
        uint32_t lo = 1u << 30, hi = 0;
        for (int k = 0; k < 600; k++) {                     /* 12 秒：两个呼吸 */
            globe_tick(&r, 20);
            if (k < 100) continue;
            globe_render(&r, out);
            uint32_t mw = globe_power_mw(out);
            if (mw < lo) lo = mw;
            if (mw > hi) hi = mw;
        }
        assert(lo > 0 && hi > lo * 2 && hi < awake_mw / 2);
    }

    /* 关机：闭眼 → 光点 → 光沉回碗沿 → 全黑；全黑以后一直黑，开机才再亮 */
    {
        static globe_t d;
        globe_init(&d, 5);
        globe_wake(&d, 1);
        for (int k = 0; k < 50; k++) globe_tick(&d, 20);
        globe_shutdown(&d);
        int front_only = 1, sunk = 0;
        for (uint32_t t = 20; t <= GLOBE_SHUTDOWN_MS + 200; t += 20) {
            globe_tick(&d, 20);
            globe_render(&d, out);
            for (int k = 0; k < GLOBE_TOTAL; k++) {
                int on = out[k * 3] | out[k * 3 + 1] | out[k * 3 + 2];
                if (t == 1300 && on && GLOBE_LEDS[k].front > 15) front_only = 0;
                if (t == 2300 && on && GLOBE_LEDS[k].polar > GLOBE_FACE_POLAR_DEG + 10) sunk++;
            }
        }
        assert(front_only && sunk > 10 && d.off);
        for (int i = 0; i < GLOBE_TOTAL * 3; i++) assert(out[i] == 0);
        globe_tick(&d, 5000);
        globe_render(&d, out);
        assert(globe_power_mw(out) == 0);
        globe_boot(&d);
        assert(!d.off && d.booting);
    }

    /* 专辑封面：左半红、右半蓝的封面浮在「颜色的海」上转。一开始整球就是封面的颜色（红、蓝，没有绿），
     * 封面那块是封面本身；转着转着封面跑到别处去 */
    {
        static globe_t c;
        static uint8_t cov[GLOBE_COVER_N * GLOBE_COVER_N * 3];
        globe_init(&c, 9);
        globe_wake(&c, 0);
        for (int y = 0; y < GLOBE_COVER_N; y++)
            for (int x = 0; x < GLOBE_COVER_N; x++) {
                uint8_t *q = &cov[(y * GLOBE_COVER_N + x) * 3];
                q[0] = x < GLOBE_COVER_N / 2 ? 230 : 20; q[1] = 30; q[2] = x < GLOBE_COVER_N / 2 ? 20 : 230;
            }
        globe_set_cover(&c, cov);
        globe_set_mode(&c, GLOBE_COVER);
        c.cover_az = 0;
        for (int k = 0; k < 40; k++) globe_tick(&c, 20);             /* 刚切过去（模式渐变 0.6 秒） */
        globe_render(&c, out);
        int sea_lit = 0, greenish = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) {
            const uint8_t *o = &out[k * 3];
            if (lit(k)) sea_lit++;
            if (o[1] > o[0] && o[1] > o[2]) greenish++;
        }
        assert(sea_lit > GLOBE_TOTAL * 98 / 100 && greenish < 10);    /* 一开始就整球都是封面的颜色 */
        for (int k = 0; k < 110; k++) globe_tick(&c, 20);            /* 一共 3 秒 */
        globe_render(&c, out);
        float az0 = c.cover_az;
        assert(az0 > 15 && az0 < 30);                                 /* 48 秒一圈：3 秒转 22.5° */
        int dark = 0, red_in = 0, blue_in = 0, back = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) {
            const globe_led_info_t *L = &GLOBE_LEDS[k];
            const uint8_t *o = &out[k * 3];
            if (!lit(k)) dark++;
            float az = atan2f(L->x, L->z) * 180 / 3.14159265f;
            float d = az - az0, pd = L->polar - GLOBE_COVER_POLAR_DEG;
            if (fabsf(pd) < 15 && d < -6 && d > -20 && o[0] > 2 * o[2] + 5) red_in++;      /* 封面左半（方位小的一边）红 */
            if (fabsf(pd) < 15 && d > 6 && d < 20 && o[2] > 2 * o[0] + 5) blue_in++;
            /* 背面（离封面最远）也亮着封面的颜色 */
            if (fabsf(d) > 150 && lit(k)) back++;
        }
        printf("封面：灯全黑的 %d 颗，封面红 %d 蓝 %d，背面亮着 %d，%u mW\n", dark, red_in, blue_in, back, globe_power_mw(out));
        fflush(stdout);
        assert(dark < GLOBE_TOTAL / 50);
        assert(red_in > 12 && blue_in > 12 && back > 100);
        assert(globe_power_mw(out) <= GLOBE_CAP_SCENE_MW);
        /* 眼睛用封面的主色（红蓝里挑，避开安全色：红会被挪到 306°/72°），换封面会渐变 */
        globe_set_cover(&c, cov);
        assert(c.cover_swap_ms == GLOBE_COVER_SWAP_MS);
        globe_tick(&c, GLOBE_COVER_SWAP_MS + 20);
        assert(c.cover_swap_ms == 0);
    }

    /* 待机：时钟 + 天气。休息时眼睛换成「12:45」和气温，球顶是天气；时钟的笔画在正前方、眼睛那一片 */
    {
        static globe_t w;
        globe_init(&w, 11);
        globe_set_clock(&w, 12, 45);
        globe_set_weather(&w, WEATHER_RAIN, 23, 0);
        face_set(&w.face, FACE_SLEEPING);
        globe_rest(&w, 1);
        for (int k = 0; k < 150; k++) globe_tick(&w, 20);
        globe_render(&w, out);
        int digits = 0, sky = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) {
            const globe_led_info_t *L = &GLOBE_LEDS[k];
            const uint8_t *o = &out[k * 3];
            if (L->front < GLOBE_FACE_HALF_DEG && L->gv >= 8 && L->gv < 15 && o[1] > 30 && o[2] > 30) digits++;
            if (L->polar < 30 && lit(k)) sky++;
        }
        printf("待机：时钟笔画 %d 颗，天上亮着 %d 颗，%u mW\n", digits, sky, globe_power_mw(out));
        fflush(stdout);
        assert(w.clock_mix > 0.99f && digits > 40 && sky > 100);
        assert(globe_power_mw(out) <= GLOBE_CAP_STANDBY_MW);                /* 待机要省电 */
        /* 换表盘：「极简」只有字、天上不亮；「窗」只有天、没有字 */
        int cnt[2][2];
        for (int s = 0; s < 2; s++) {
            globe_set_standby(&w, s ? STANDBY_SKY : STANDBY_MINIMAL);
            for (int k = 0; k < 60; k++) globe_tick(&w, 20);
            globe_render(&w, out);
            cnt[s][0] = cnt[s][1] = 0;
            for (int k = 0; k < GLOBE_TOTAL; k++) {
                const globe_led_info_t *L = &GLOBE_LEDS[k];
                const uint8_t *o = &out[k * 3];
                if (L->front < GLOBE_FACE_HALF_DEG && L->gv >= 8 && L->gv < 15 && o[1] > 30 && o[2] > 30) cnt[s][0]++;
                if (L->polar < 30 && lit(k)) cnt[s][1]++;
            }
        }
        printf("表盘：极简 字 %d / 天 %d；窗 字 %d / 天 %d\n", cnt[0][0], cnt[0][1], cnt[1][0], cnt[1][1]);
        assert(cnt[0][0] > 40 && cnt[0][1] == 0 && cnt[1][0] < 10 && cnt[1][1] > 100);
        /* 改成「闭着的眼睛」：时钟收掉 */
        globe_set_standby(&w, STANDBY_EYES);
        for (int k = 0; k < 150; k++) globe_tick(&w, 20);
        assert(w.clock_mix == 0);
    }

    /* 日出：一开始只有碗沿那一圈亮、偏红；到最后整球亮、偏暖白 */
    {
        static globe_t s;
        globe_init(&s, 12);
        globe_wake(&s, 0);
        globe_set_sunrise(&s, 0.2f);
        globe_tick(&s, 20);
        globe_render(&s, out);
        int low = 0, high = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) {
            if (GLOBE_LEDS[k].polar > 85 && out[k * 3] > out[k * 3 + 2]) low++;
            if (GLOBE_LEDS[k].polar < 30 && lit(k)) high++;
        }
        assert(low > 200 && high == 0);
        globe_set_sunrise(&s, 1);
        globe_render(&s, out);
        high = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) if (GLOBE_LEDS[k].polar < 30 && out[k * 3 + 1] > 0 && out[k * 3] >= out[k * 3 + 2]) high++;   /* 整球亮会被 11 W 上限压暗，只看亮没亮、偏不偏暖 */
        assert(high > 120);   /* 球顶 7 圈一共 168 颗 */
    }

    /* 进度光带：还剩一半，就是从正前方往右转半圈亮着；时间到了整圈闪 */
    {
        static globe_t b;
        globe_init(&b, 13);
        globe_wake(&b, 0);
        globe_set_band(&b, BAND_TIMER, 0.5f);
        for (int k = 0; k < 30; k++) globe_tick(&b, 20);                  /* 眼睛先暗下去 */
        globe_render(&b, out);
        int first = 0, second = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) {
            if (GLOBE_LEDS[k].polar < (GLOBE_ROWS - 3.5f) * GLOBE_ROW_DEG || GLOBE_LEDS[k].polar > (GLOBE_ROWS - 1.5f) * GLOBE_ROW_DEG || !lit(k)) continue;
            float f = atan2f(GLOBE_LEDS[k].x, GLOBE_LEDS[k].z) / (2 * 3.14159265f);
            if (f < 0) f += 1;
            if (f > 0.05f && f < 0.45f && out[k * 3 + 2] > 10) first++;
            if (f > 0.55f && f < 0.95f && out[k * 3 + 2] > 10) second++;
        }
        assert(first > 30 && second == 0);
        globe_set_steps(&b, 2, 5);
        globe_render(&b, out);
        int dots = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) if (GLOBE_LEDS[k].polar < 9 * GLOBE_ROW_DEG && lit(k)) dots++;
        assert(dots > 5);
    }

    /* 戴着头盔放封面：封面固定在脸的窗口里，不转——过几秒，封面角度不变，窗口里的画面也不变（只差节拍的那点亮暗，这里没节拍） */
    {
        static globe_t h;
        static uint8_t cov[GLOBE_COVER_N * GLOBE_COVER_N * 3], a[GLOBE_TOTAL * 3], b2[GLOBE_TOTAL * 3];
        globe_init(&h, 9);
        globe_wake(&h, 0);
        for (int i = 0; i < GLOBE_COVER_N * GLOBE_COVER_N * 3; i++) cov[i] = (uint8_t)(i * 37);
        globe_set_cover(&h, cov);
        globe_set_mode(&h, GLOBE_COVER);
        globe_set_accessory(&h, GLOBE_ACC_HELMET);
        for (int k = 0; k < 100; k++) globe_tick(&h, 20);
        float az0 = h.cover_az;
        globe_render(&h, a);
        for (int k = 0; k < 250; k++) globe_tick(&h, 20);            /* 再过 5 秒 */
        globe_render(&h, b2);
        assert(h.cover_az == az0);
        int diff = 0, shown = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) {
            if (a[k * 3] | a[k * 3 + 1] | a[k * 3 + 2]) shown++;
            for (int j = 0; j < 3; j++) if (abs(a[k * 3 + j] - b2[k * 3 + j]) > 20) { diff++; break; }
        }
        assert(shown > 100 && diff < shown / 20);
    }

    /* 找拍子：混音很满（低音一直顶在高处，鼓点只让它多冒一点）的歌也要认得出；没有鼓的慢歌不能乱闪 */
    {
        static globe_t m;
        uint8_t lv[GLOBE_BANDS];
        for (int song = 0; song < 2; song++) {
            globe_init(&m, 3);
            globe_wake(&m, 1);
            globe_set_mode(&m, GLOBE_MUSIC);
            int beats = 0;
            for (int f = 0; f < 500; f++) {                                   /* 10 秒，每 20 ms 一帧；120 BPM = 每 25 帧一拍 */
                globe_tick(&m, 20);
                int ph = f % 25;
                for (int i = 0; i < GLOBE_BANDS; i++) {
                    float base = 215 - i * 6 + 4 * sinf(f * 0.37f + i) + 3 * sinf(f * 0.11f * (i + 1));
                    float kick = song == 0 && ph < 3 ? (i < 3 ? 22 : 8) * (1 - ph / 3.0f) : 0;
                    lv[i] = (uint8_t)fminf(255, base + kick);
                }
                float before = m.beat;
                globe_music_levels(&m, lv);
                if (m.beat >= 0.999f && before < 0.9f && f > 50) beats++;   /* 头一秒在熟悉这首歌，不算 */
            }
            if (song == 0) assert(beats >= 16 && beats <= 19);                 /* 9 秒 ≈ 18 拍 */
            else assert(beats <= 1);
        }
    }

    printf("球面层测试通过\n");
    return 0;
}
