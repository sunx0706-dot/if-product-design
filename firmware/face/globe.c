#include "globe.h"

#include <math.h>
#include <string.h>

#define PI 3.14159265f
#define DEG (PI / 180.0f)

globe_led_info_t GLOBE_LEDS[GLOBE_TOTAL];

static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

static void hsv(float h, float s, float v, float rgb[3]) {
    h = fmodf(h, 360.0f);
    if (h < 0) h += 360.0f;
    float c = v * s, x = c * (1 - fabsf(fmodf(h / 60.0f, 2.0f) - 1)), m = v - c;
    float r = 0, g = 0, b = 0;
    switch ((int)(h / 60.0f)) {
    case 0: r = c; g = x; break;
    case 1: r = x; g = c; break;
    case 2: g = c; b = x; break;
    case 3: g = x; b = c; break;
    case 4: r = x; b = c; break;
    default: r = c; b = x; break;
    }
    rgb[0] = r + m; rgb[1] = g + m; rgb[2] = b + m;
}

static float hue_of(const uint8_t c[3]) {
    float r = c[0] / 255.0f, g = c[1] / 255.0f, b = c[2] / 255.0f;
    float mx = fmaxf(r, fmaxf(g, b)), mn = fminf(r, fminf(g, b)), d = mx - mn;
    if (d <= 0) return 0;
    float h = mx == r ? fmodf((g - b) / d, 6.0f) : mx == g ? (b - r) / d + 2 : (r - g) / d + 4;
    h *= 60.0f;
    return h < 0 ? h + 360.0f : h;
}

/* 安全颜色的色相：静音红 0°、等确认琥珀 42°、出错粉红 336°。两边各留 30°，
 * 合起来 306°–72° 这一段眼睛不能用，挪到最近的边上。 */
#define SAFE_LO 72.0f
#define SAFE_HI 306.0f

float globe_eye_hue(float h) {
    h = fmodf(h, 360.0f);
    if (h < 0) h += 360.0f;
    if (h >= SAFE_LO && h <= SAFE_HI) return h;
    float up = h <= SAFE_LO ? SAFE_LO - h : SAFE_LO + 360.0f - h;   /* 往上转到 72° 的距离 */
    float down = h >= SAFE_HI ? h - SAFE_HI : h + 360.0f - SAFE_HI;  /* 往下转到 306° 的距离 */
    return up <= down ? SAFE_LO : SAFE_HI;
}

static void build_map(void) {
    const float cp = cosf(GLOBE_FACE_POLAR_DEG * DEG), sp = sinf(GLOBE_FACE_POLAR_DEG * DEG);
    const float s = sinf(GLOBE_FACE_HALF_DEG * DEG);
    int k = 0;
    for (int p = 0; p < GLOBE_PIECES; p++)
        for (int strand = 0; strand < 2; strand++) {
            const globe_led_t *tab = strand == 0 ? GLOBE_A : GLOBE_B;
            int n = strand == 0 ? GLOBE_LED_A : GLOBE_LED_B;
            for (int i = 0; i < n; i++, k++) {
                globe_led_info_t *L = &GLOBE_LEDS[k];
                float th = tab[i].row * GLOBE_ROW_DEG * DEG;
                float az = (tab[i].az_cdeg / 100.0f + p * 120.0f - GLOBE_FRONT_AZ_DEG) * DEG;   /* 正前方 = 接缝 */
                L->polar = tab[i].row * GLOBE_ROW_DEG;
                L->x = sinf(th) * sinf(az);
                L->y = cosf(th);
                L->z = sinf(th) * cosf(az);
                /* 眼睛中心方向 c = (0, cos82°, sin82°)；网格「右」= x，网格「上」= u = (0, sin82°, −cos82°) */
                float dc = L->y * cp + L->z * sp;
                L->front = acosf(clampf(dc, -1, 1)) / DEG;
                if (L->front < GLOBE_FACE_HALF_DEG) {
                    float px = L->x, py = L->y * sp - L->z * cp;
                    L->gu = GLOBE_GRID_CU + px / s * GLOBE_GRID_SPAN;
                    L->gv = GLOBE_GRID_CV - py / s * GLOBE_GRID_SPAN;
                } else {
                    L->gu = L->gv = -1;
                }
            }
        }
}

void globe_init(globe_t *g, uint32_t seed) {
    memset(g, 0, sizeof(*g));
    face_init(&g->face, seed);
    g->mode = g->prev_mode = GLOBE_FACE;
    g->ambient_rgb[0] = 255; g->ambient_rgb[1] = 150; g->ambient_rgb[2] = 80;   /* 默认暖光 */
    g->ambient_style = AMBIENT_BREATHE;
    g->music_hue = 200;
    g->brightness = 255;
    g->awake = 1;
    g->eyes = 1;
    build_map();
}

void globe_set_mode(globe_t *g, globe_mode_t m) {
    if (m == g->mode) return;
    g->prev_mode = g->mode;
    g->mode = m;
    g->mode_fade_ms = GLOBE_MODE_FADE_MS;
}

void globe_set_ambient(globe_t *g, uint8_t r, uint8_t gg, uint8_t b, ambient_style_t style) {
    g->ambient_rgb[0] = r; g->ambient_rgb[1] = gg; g->ambient_rgb[2] = b;
    g->ambient_style = style;
}

void globe_music_levels(globe_t *g, const uint8_t levels[GLOBE_BANDS]) {
    float bass_before = g->bands[0] + g->bands[1];
    for (int i = 0; i < GLOBE_BANDS; i++) {
        float v = levels[i] / 255.0f;
        g->bands[i] += (v - g->bands[i]) * (v > g->bands[i] ? 0.6f : 0.15f);   /* 起得快、落得慢 */
    }
    float bass = g->bands[0] + g->bands[1];
    if (bass - bass_before > 0.25f && g->beat < 0.4f) {   /* 低音突然变大 = 一拍 */
        g->beat = 1;
        g->music_hue += 10;
    }
}

void globe_wake(globe_t *g, int on) { g->awake = on ? 1 : 0; }

static float approach(float v, float target, float step) {
    return v < target ? fminf(target, v + step) : fmaxf(target, v - step);
}

void globe_tick(globe_t *g, uint32_t dt_ms) {
    face_tick(&g->face, dt_ms);
    g->t_ms += dt_ms;
    g->mode_fade_ms = dt_ms >= g->mode_fade_ms ? 0 : g->mode_fade_ms - dt_ms;
    g->beat *= expf(-(float)dt_ms / 180.0f);
    g->music_hue = fmodf(g->music_hue + dt_ms * 0.012f, 360.0f);     /* 30 秒转一圈色相 */
    int scene = g->mode != GLOBE_FACE;
    g->window = approach(g->window, g->awake && scene ? 1.0f : 0.0f, (float)dt_ms / GLOBE_WINDOW_MS);
    g->eyes = approach(g->eyes, g->awake ? 1.0f : 0.0f, (float)dt_ms / 300.0f);
}

/* 底层灯效：某个模式下某颗灯的颜色（0–1，按人眼亮度，后面再做 gamma） */
static void scene_color(const globe_t *g, globe_mode_t m, const globe_led_info_t *L, float rgb[3]) {
    float t = g->t_ms / 1000.0f;
    if (m == GLOBE_FACE) {
        rgb[0] = rgb[1] = rgb[2] = 0;
        return;
    }
    if (m == GLOBE_AMBIENT) {
        float base[3] = {g->ambient_rgb[0] / 255.0f, g->ambient_rgb[1] / 255.0f, g->ambient_rgb[2] / 255.0f};
        float k = 1;
        if (g->ambient_style == AMBIENT_BREATHE) {
            k = 0.6f + 0.4f * sinf(2 * PI * t / 6.0f);
        } else if (g->ambient_style == AMBIENT_AURORA) {
            /* 极光：在设定颜色附近 ±30° 色相里，一条条斜着慢慢飘 */
            float az = atan2f(L->x, L->z);
            float w = sinf(L->polar * 0.06f + az * 2 + t * 0.35f) + 0.6f * sinf(L->polar * 0.11f - az * 3 - t * 0.21f);
            float mx = fmaxf(base[0], fmaxf(base[1], base[2]));
            hsv(hue_of(g->ambient_rgb) + 30 * w / 1.6f, 0.8f, mx, base);
            k = 0.55f + 0.45f * (0.5f + 0.5f * w / 1.6f);
        }
        for (int i = 0; i < 3; i++) rgb[i] = base[i] * k;
        return;
    }
    /* 音乐：一圈圈往下流。球顶是高音、越往下越是低音；颜色沿纬度慢慢变，打拍子时下半球闪一下 */
    float lat = clampf(L->polar / (GLOBE_ROWS * GLOBE_ROW_DEG), 0, 1);      /* 0 球顶 → 1 碗沿 */
    int band = (int)((1 - lat) * (GLOBE_BANDS - 0.001f));
    float phase = L->polar * 0.045f - t * 0.9f;                              /* 波纹往下走 */
    float wave = 0.5f + 0.5f * sinf(2 * PI * phase);
    float level = powf(g->bands[band], 1.3f);
    float v = clampf(0.05f + 0.95f * level * (0.45f + 0.55f * wave) + 0.4f * g->beat * lat * lat, 0, 1);
    hsv(g->music_hue + lat * 70 + 20 * sinf(2 * PI * phase), 0.85f, v, rgb);
}

/* 「离边多远」：把表情的亮度图模糊一下（两遍 5×5 方框，约等于半径 3 格的高斯）。
 * 形状正中间 ≈ 1，越靠边越小，边外一两格还剩一点——用来做从中间到边上的渐变和外面一圈淡淡的光晕。 */
static float DEPTH[FACE_GRID * FACE_GRID];

static void build_depth(const uint8_t *grid) {
    static float a[FACE_GRID * FACE_GRID], b[FACE_GRID * FACE_GRID];
    float top = 0;
    for (int i = 0; i < FACE_GRID * FACE_GRID; i++) {
        const uint8_t *p = &grid[i * 3];
        a[i] = fmaxf(p[0], fmaxf(p[1], p[2]));
        if (a[i] > top) top = a[i];
    }
    if (top <= 0) { memset(DEPTH, 0, sizeof(DEPTH)); return; }
    for (int i = 0; i < FACE_GRID * FACE_GRID; i++) a[i] /= top;
    for (int pass = 0; pass < 2; pass++) {
        for (int y = 0; y < FACE_GRID; y++)              /* 横着 */
            for (int x = 0; x < FACE_GRID; x++) {
                float s = 0;
                for (int d = -2; d <= 2; d++) { int xx = x + d; if (xx >= 0 && xx < FACE_GRID) s += a[y * FACE_GRID + xx]; }
                b[y * FACE_GRID + x] = s / 5;
            }
        for (int y = 0; y < FACE_GRID; y++)              /* 竖着 */
            for (int x = 0; x < FACE_GRID; x++) {
                float s = 0;
                for (int d = -2; d <= 2; d++) { int yy = y + d; if (yy >= 0 && yy < FACE_GRID) s += b[yy * FACE_GRID + x]; }
                a[y * FACE_GRID + x] = s / 5;
            }
    }
    /* 按附近（7×7 格）最深的地方归一：细的形状（静音那一道、眨眼那一条）正中间也是 1，不会整条都暗 */
    for (int y = 0; y < FACE_GRID; y++)
        for (int x = 0; x < FACE_GRID; x++) {
            float m = 0;
            for (int dy = -3; dy <= 3; dy++)
                for (int dx = -3; dx <= 3; dx++) {
                    int xx = x + dx, yy = y + dy;
                    if (xx >= 0 && yy >= 0 && xx < FACE_GRID && yy < FACE_GRID) m = fmaxf(m, a[yy * FACE_GRID + xx]);
                }
            DEPTH[y * FACE_GRID + x] = m > 0.02f ? a[y * FACE_GRID + x] / m : 0;
        }
}

static float depth_at(float u, float v) {
    int u0 = (int)floorf(u), v0 = (int)floorf(v);
    float fu = u - u0, fv = v - v0, s = 0;
    for (int dv = 0; dv < 2; dv++)
        for (int du = 0; du < 2; du++) {
            int cu = u0 + du, cv = v0 + dv;
            if (cu < 0 || cv < 0 || cu >= FACE_GRID || cv >= FACE_GRID) continue;
            s += (du ? fu : 1 - fu) * (dv ? fv : 1 - fv) * DEPTH[cv * FACE_GRID + cu];
        }
    return s;
}

/* 一颗灯的颜色。网格和灯珠不是一一对齐的，所以：
 *   形状：在 4 个格子之间平滑取值，按 50% 切出「在眼睛里 / 外」，边沿着真正的形状走，整齐不参差；
 *   眼睛里面一样亮；
 *   渐变：只往外多一圈——紧贴着边的那一圈灯淡淡亮（看起来约 40%），再往外全黑。
 * 颜色取附近最亮那一格的颜色（只改亮度，不改颜色）。 */
#define EYE_HALO 0.40f      /* 外面那一圈看起来的亮度（相对眼睛里面） */

static void sample_face(const uint8_t *grid, float u, float v, float rgb[3]) {
    rgb[0] = rgb[1] = rgb[2] = 0;
    if (u < -2.5f || v < -2.5f || u > FACE_GRID + 1.5f || v > FACE_GRID + 1.5f) return;
    int u0 = (int)floorf(u), v0 = (int)floorf(v);
    float fu = u - u0, fv = v - v0, mix = 0, top = 0;
    const uint8_t *brightest = 0;
    for (int dv = -1; dv < 3; dv++)                       /* 颜色：周围 4×4 格里最亮那一格 */
        for (int du = -1; du < 3; du++) {
            int cu = u0 + du, cv = v0 + dv;
            if (cu < 0 || cv < 0 || cu >= FACE_GRID || cv >= FACE_GRID) continue;
            const uint8_t *p = &grid[(cv * FACE_GRID + cu) * 3];
            float m = fmaxf(p[0], fmaxf(p[1], p[2])) / 255.0f;
            if (du >= 0 && du < 2 && dv >= 0 && dv < 2) mix += (du ? fu : 1 - fu) * (dv ? fv : 1 - fv) * m;
            if (m > top) { top = m; brightest = p; }
        }
    if (!brightest) return;
    float t = clampf((mix / top - 0.4f) / 0.2f, 0, 1);
    float inside = t * t * (3 - 2 * t);                   /* 0 外 → 1 里 */
    float d = depth_at(u, v);
    float h = clampf((d - 0.22f) / 0.12f, 0, 1);
    float halo = EYE_HALO * h * h * (3 - 2 * h);         /* 外面：只有紧贴着边的那一圈灯淡淡亮，再往外就黑了 */
    float k = inside + (1 - inside) * halo;             /* 这是「人眼看着多亮」：眼睛里面一样亮 */
    k = k * k * sqrtf(sqrtf(k));                          /* ≈ k^2.25：换成灯珠的占空比（人眼对暗处更敏感） */
    for (int i = 0; i < 3; i++) rgb[i] = k * brightest[i] / 255.0f;
}

uint32_t globe_power_mw(const uint8_t out[GLOBE_TOTAL * 3]) {
    uint32_t sum = 0;
    for (int i = 0; i < GLOBE_TOTAL * 3; i++) sum += out[i];
    return (uint32_t)(sum * GLOBE_MA_PER_CHANNEL * 5.0f / 255.0f);
}

void globe_render(globe_t *g, uint8_t out[GLOBE_TOTAL * 3]) {
    static uint8_t grid[FACE_GRID * FACE_GRID * 3];
    g->face.brightness = 255;
    g->face.power_cap = 0;
    face_render(&g->face, grid);
    build_depth(grid);
    int safety = FACE_DEFS[face_shown(&g->face)].safety;
    float mix = g->mode_fade_ms ? (float)g->mode_fade_ms / GLOBE_MODE_FADE_MS : 0;   /* 旧模式还占多少 */
    float music_w = (g->mode == GLOBE_MUSIC ? 1 - mix : 0) + (g->prev_mode == GLOBE_MUSIC ? mix : 0);
    /* 眼睛的颜色：放歌时用音乐此刻的主色（避开安全色）；安全表情永远用自己的颜色 */
    float tint[3];
    hsv(globe_eye_hue(g->music_hue), 0.65f, 1, tint);
    float tint_w = safety ? 0 : music_w * g->window;
    float radius = g->window * (GLOBE_FACE_HALF_DEG + 8) - 8;             /* 窗口半径（度），边缘 8° 软过渡 */
    float duck = 1 - 0.35f * g->window;                                   /* 被叫到时音乐声音变小，灯也收一点 */
    float scale = g->brightness / 255.0f;
    for (int k = 0; k < GLOBE_TOTAL; k++) {
        const globe_led_info_t *L = &GLOBE_LEDS[k];
        float a[3], b[3], c[3];
        scene_color(g, g->mode, L, a);
        if (mix > 0) {
            scene_color(g, g->prev_mode, L, b);
            for (int i = 0; i < 3; i++) a[i] = a[i] * (1 - mix) + b[i] * mix;
        }
        float hole = clampf((L->front - radius) / 8.0f, 0, 1) * duck;
        float face[3] = {0, 0, 0};
        if (L->front < GLOBE_FACE_HALF_DEG && g->eyes > 0) {
            sample_face(grid, L->gu, L->gv, face);
            if (tint_w > 0) {
                float lum = fmaxf(face[0], fmaxf(face[1], face[2]));
                for (int i = 0; i < 3; i++) face[i] = face[i] * (1 - tint_w) + lum * tint[i] * tint_w;
            }
        }
        for (int i = 0; i < 3; i++) {
            float s = a[i] * hole;
            c[i] = s * s * sqrtf(s) /* ≈ s^2.5：人眼亮度 → 灯珠占空比 */ + face[i] * g->eyes;
            out[k * 3 + i] = (uint8_t)(clampf(c[i] * scale, 0, 1) * 255.0f + 0.5f);
        }
    }
    /* 功耗上限：超了就整体按比例调暗 */
    int scene = g->mode != GLOBE_FACE || mix > 0;
    uint32_t cap = scene ? GLOBE_CAP_SCENE_MW : GLOBE_CAP_FACE_MW;
    uint32_t mw = globe_power_mw(out);
    if (mw > cap) {
        uint32_t k = (uint32_t)((uint64_t)cap * 65536 / mw);
        for (int i = 0; i < GLOBE_TOTAL * 3; i++) out[i] = (uint8_t)((out[i] * k) >> 16);
    }
}
