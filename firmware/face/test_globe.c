/* 在电脑上测试球面层：make test */
#include <assert.h>
#include <math.h>
#include <stdio.h>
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

    printf("球面层测试通过\n");
    return 0;
}
