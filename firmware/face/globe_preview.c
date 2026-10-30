/* 生成网页预览的数据：跑一段剧本，把每一帧 1800 颗灯的颜色写进 preview/globe_data.js。
 * 网页（globe_preview.html）只负责把这些颜色画在 3D 球上，灯效全部来自真正的固件代码。 */
#include <math.h>
#include <stdio.h>
#include "globe.h"

#define FPS 15

static const char B64[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

static void b64(FILE *f, const uint8_t *p, int n) {
    for (int i = 0; i < n; i += 3) {
        uint32_t v = p[i] << 16 | (i + 1 < n ? p[i + 1] << 8 : 0) | (i + 2 < n ? p[i + 2] : 0);
        fputc(B64[v >> 18 & 63], f);
        fputc(B64[v >> 12 & 63], f);
        fputc(i + 1 < n ? B64[v >> 6 & 63] : '=', f);
        fputc(i + 2 < n ? B64[v & 63] : '=', f);
    }
}

/* 假的音乐：每分钟 120 拍，低音每拍一下，其他频段随便起伏 */
static void fake_music(uint32_t t, uint8_t lv[GLOBE_BANDS]) {
    float beat = expf(-(float)(t % 500) / 120.0f);
    for (int i = 0; i < GLOBE_BANDS; i++) {
        float v = i < 2 ? 0.35f + 0.65f * beat
                        : 0.35f + 0.3f * sinf(t * 0.0021f * (i + 1) + i) + 0.2f * sinf(t * 0.0057f + i * 2.1f);
        lv[i] = (uint8_t)(fmaxf(0, fminf(1, v)) * 255);
    }
}

/* 两张自己画的「专辑封面」（预览用）：落日海面、青色底上的圆和斜条 */
static void make_cover(int which, uint8_t *c) {
    for (int y = 0; y < GLOBE_COVER_N; y++)
        for (int x = 0; x < GLOBE_COVER_N; x++) {
            float u = (x + 0.5f) / GLOBE_COVER_N, v = (y + 0.5f) / GLOBE_COVER_N, r, g, b;
            if (which == 0) {
                float k = v / 0.62f;                                        /* 天：紫 → 橙 */
                r = 70 + 180 * k; g = 25 + 95 * k * k; b = 100 - 60 * k;
                float d = hypotf(u - 0.5f, (v - 0.5f) * 1.1f);
                if (d < 0.2f) { r = 255; g = 205; b = 120; }                /* 太阳 */
                if (v > 0.62f) {                                            /* 海：深蓝，中间一条橙色倒影 */
                    float refl = expf(-powf((u - 0.5f) / (0.06f + 0.25f * (v - 0.62f)), 2)) * (0.5f + 0.5f * sinf(v * 90));
                    r = 25 + 220 * refl; g = 30 + 120 * refl; b = 75 - 30 * refl;
                }
            } else {
                r = 18; g = 128 + 30 * v; b = 140;                          /* 青色底 */
                if (hypotf(u - 0.62f, v - 0.4f) < 0.26f) { r = 240; g = 222; b = 180; }   /* 奶白的圆 */
                if (fabsf((u - v) - 0.12f) < 0.08f) { r = 232; g = 92; b = 125; }        /* 粉色斜条 */
            }
            uint8_t *q = &c[(y * GLOBE_COVER_N + x) * 3];
            q[0] = (uint8_t)fmaxf(0, fminf(255, r)); q[1] = (uint8_t)fmaxf(0, fminf(255, g)); q[2] = (uint8_t)fmaxf(0, fminf(255, b));
        }
}

typedef struct { float t; const char *label; } cue_t;

int main(void) {
    static globe_t g;
    static uint8_t out[GLOBE_TOTAL * 3];
    globe_init(&g, 3);
    FILE *f = fopen("preview/globe_data.js", "w");
    if (!f) return 1;
    fprintf(f, "window.GLOBE={n:%d,fps:%d,pos:[", GLOBE_TOTAL, FPS);
    for (int k = 0; k < GLOBE_TOTAL; k++)
        fprintf(f, "%s%d,%d,%d", k ? "," : "", (int)(GLOBE_LEDS[k].x * 1000), (int)(GLOBE_LEDS[k].y * 1000),
                (int)(GLOBE_LEDS[k].z * 1000));
    /* 「满亮」是多少：平静的眼睛在功耗上限下，最亮那颗灯的数值。网页按它定曝光，让眼睛看起来和效果图一样亮 */
    {
        static globe_t t;
        globe_init(&t, 1);
        globe_tick(&t, 20);
        globe_render(&t, out);
        int full = 1;
        for (int i = 0; i < GLOBE_TOTAL * 3; i++) if (out[i] > full) full = out[i];
        fprintf(f, "],full:%d", full);
    }
    /* 网页里实时变形用：每颗灯在表情网格里的位置（列 ×1000、行）和离表情中心多远（度）——和 globe.c 的 sample_face 一样取值 */
    fprintf(f, ",gu:[");
    for (int k = 0; k < GLOBE_TOTAL; k++) fprintf(f, "%s%d", k ? "," : "", (int)lroundf(GLOBE_LEDS[k].gu * 1000));
    fprintf(f, "],gv:[");
    for (int k = 0; k < GLOBE_TOTAL; k++) fprintf(f, "%s%d", k ? "," : "", (int)GLOBE_LEDS[k].gv);
    fprintf(f, "],front:[");
    for (int k = 0; k < GLOBE_TOTAL; k++) fprintf(f, "%s%d", k ? "," : "", GLOBE_LEDS[k].front < GLOBE_FACE_HALF_DEG ? 1 : 0);
    fprintf(f, "]");
    fprintf(f, ",cam:%.1f,cues:[", GLOBE_CAMERA_POLAR_DEG);
    const cue_t cues[] = {
        {0, "开机：碗沿一个光点绕一圈，光从底下流进球里，聚成一点，眼睛慢慢睁开一半、停一下再完全睁开，左右看看"},
        {7, "醒着：正前方一双大眼睛，其他地方全黑"},
        {11, "说话：嘴巴跟着声音动"},
        {14, "休息：没人、没说话一阵子，闭上眼睛暗暗地呼吸（不是全黑）"},
        {17, "氛围灯：整球亮（极光）"},
        {22.5f, "放歌：整球按纬度一圈圈往下流，跟着节拍闪"},
        {29.5f, "放歌时叫它：正前方开一个黑窗口，眼睛用音乐的颜色睁开"},
        {35.5f, "需要确认时：琥珀色是安全颜色，不会被音乐借走"},
        {38.5f, "说完了：窗口合上，音乐继续"},
        {40.5f, "放歌（有封面）：整球是这张专辑封面的颜色化成的一片海，慢慢流动起伏；专辑封面浮在海上，慢慢绕着球转"},
        {47, "换下一首：封面和整片海一起渐变成新专辑的颜色"},
        {53, "待机（没人时）：时钟和气温轮流显示在眼睛的位置，球顶一直画着天气（这里是下雨）"},
        {58, "晚上待机：时钟更暗，球顶是夜空和星星"},
        {63, "晨间唤醒：闹钟前光从碗沿慢慢升起来，像日出，从深红到暖白"},
        {69, "闹钟响：醒过来，碰一下底座就停，接着说早上好、今天的天气和日程"},
        {74, "专注陪伴：认真的表情，碗沿上方一圈蓝色光带显示这一段还剩多少"},
        {79, "做饭助手：球顶一圈小点是第几步，紫色光带是计时器，时间到了闪一下"},
        {85, "睡前：暖光在十几分钟里慢慢暗下去，最后睡着（这里加速了）"},
        {91.5f, "对它说「关机」：眼睛慢慢闭上，收成一个光点，光沉回碗沿，全黑（只有关机才全黑）"},
    };
    int nc = sizeof(cues) / sizeof(cues[0]);
    for (int i = 0; i < nc; i++) fprintf(f, "%s[%.1f,\"%s\"]", i ? "," : "", cues[i].t, cues[i].label);
    fprintf(f, "],frames:\"");
    const float END = 96, BOOT = 7;                      /* 前 7 秒是开机动画 */
    globe_boot(&g);
    uint8_t lv[GLOBE_BANDS];
    static uint8_t cover[GLOBE_COVER_N * GLOBE_COVER_N * 3];
    int swapped = 0;
    int frames = 0;
    for (uint32_t t = 0; t < END * 1000; t += 1000 / FPS) {
        float s = t / 1000.0f - BOOT;
        /* 剧本 */
        if (s < 0) { }
        else if (s < 4) { face_set(&g.face, FACE_CALM); }
        else if (s < 7) { face_set(&g.face, FACE_HAPPY); face_set_talk(&g.face, (uint8_t)(120 + 120 * sinf(t * 0.017f))); }
        else if (s < 10) { face_set_talk(&g.face, 0); face_set(&g.face, FACE_SLEEPING); globe_rest(&g, 1); }
        else if (s < 15.5f) { globe_rest(&g, 0); globe_wake(&g, 0); globe_set_ambient(&g, 120, 90, 255, AMBIENT_AURORA); globe_set_mode(&g, GLOBE_AMBIENT); }
        else if (s < 22.5f) { globe_set_mode(&g, GLOBE_MUSIC); }
        else if (s < 28.5f) { globe_wake(&g, 1); face_set(&g.face, s < 25.5f ? FACE_LISTENING : FACE_HAPPY);
                              face_set_talk(&g.face, s >= 25.5f && s < 27.5f ? (uint8_t)(120 + 120 * sinf(t * 0.017f)) : 0); }
        else if (s < 31.5f) { face_set_talk(&g.face, 0); face_set(&g.face, FACE_CONFIRM); }
        else if (s < 33.5f) { globe_wake(&g, 0); face_set(&g.face, FACE_CALM); }
        else if (s < 46) {
            if (g.mode != GLOBE_COVER) { make_cover(0, cover); globe_set_cover(&g, cover); g.cover_az = -40; globe_set_mode(&g, GLOBE_COVER); }
            if (s >= 40 && !swapped) { make_cover(1, cover); globe_set_cover(&g, cover); swapped = 1; }
        }
        else if (s < 51) {                                     /* 待机：时钟 + 天气（下雨） */
            globe_set_mode(&g, GLOBE_FACE); face_set(&g.face, FACE_SLEEPING); globe_rest(&g, 1);
            globe_set_clock(&g, 15, 42); globe_set_weather(&g, WEATHER_RAIN, 23, 0);
        }
        else if (s < 56) { globe_set_clock(&g, 22, 30); globe_set_weather(&g, WEATHER_CLEAR, 18, 1); }
        else if (s < 62) {                                     /* 日出（6 秒走完，实际是闹钟前 15 分钟） */
            globe_set_weather(&g, WEATHER_CLEAR, 16, 0);
            globe_set_clock(&g, 7, 15 + (int)((s - 56) * 2.5f)); globe_set_sunrise(&g, (s - 56) / 6);
        }
        else if (s < 64.5f) { globe_rest(&g, 0); globe_wake(&g, 1); face_set(&g.face, FACE_WOW); globe_set_clock(&g, 7, 30); }
        else if (s < 67) { globe_set_sunrise(&g, 1 - (s - 64.5f) / 2.5f); face_set(&g.face, FACE_HAPPY);
                           face_set_talk(&g.face, (uint8_t)(120 + 120 * sinf(t * 0.017f))); }
        else if (s < 72) { face_set_talk(&g.face, 0); globe_set_sunrise(&g, 0); face_set(&g.face, FACE_FOCUS);
                           globe_set_band(&g, BAND_FOCUS, 0.8f - (s - 67) * 0.06f); }
        else if (s < 78) {
            face_set(&g.face, FACE_CALM); globe_set_steps(&g, 3, 6);
            if (s < 77) globe_set_band(&g, BAND_TIMER, (77 - s) / 5 * 0.4f);
            else if (g.band != BAND_NONE) { globe_set_band(&g, BAND_NONE, 0); globe_band_flash(&g); face_set(&g.face, FACE_EXCLAIM); }
        }
        else if (s < 84) {                                     /* 睡前：暖光慢慢暗 */
            globe_set_steps(&g, 0, 0); face_set(&g.face, FACE_SLEEPY); globe_wake(&g, 0);
            globe_set_ambient(&g, 255, 140, 60, AMBIENT_BREATHE); globe_set_mode(&g, GLOBE_AMBIENT);
            float u = 1 - (s - 78) / 6; g.night_dim = u * u;
        }
        else if (s < 84.5f) { g.night_dim = 1; globe_set_mode(&g, GLOBE_FACE); globe_wake(&g, 1); face_set(&g.face, FACE_CALM); }   /* 关机前先看着你，再关 */
        else { globe_shutdown(&g); }
        if (g.mode >= GLOBE_MUSIC || g.prev_mode >= GLOBE_MUSIC) { fake_music(t, lv); globe_music_levels(&g, lv); }
        globe_tick(&g, 1000 / FPS);
        globe_render(&g, out);
        b64(f, out, sizeof(out));
        frames++;
    }
    fprintf(f, "\"};\n");
    fclose(f);
    printf("预览：%d 帧 → preview/globe_data.js\n", frames);
    return 0;
}
