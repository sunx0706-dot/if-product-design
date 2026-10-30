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
                float dc = L->y * cp + L->z * sp;                 /* 和表情区域中心的夹角 */
                L->front = acosf(clampf(dc, -1, 1)) / DEG;
                float azd = atan2f(L->x, L->z) / DEG;             /* 从正前方往右多少度 */
                L->gu = FACE_GRID / 2 - 0.5f + azd / GLOBE_GRID_COL_DEG;
                L->gv = (float)(tab[i].row - GLOBE_GRID_ROW0);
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

/* ---------------- 专辑封面 ---------------- */

void globe_set_cover(globe_t *g, const uint8_t rgb[GLOBE_COVER_N * GLOBE_COVER_N * 3]) {
    const int n = GLOBE_COVER_N * GLOBE_COVER_N;
    if (g->has_cover) {
        memcpy(g->cover_old, g->cover, sizeof(g->cover));
        g->cover_swap_ms = GLOBE_COVER_SWAP_MS;
    }
    memcpy(g->cover, rgb, sizeof(g->cover));
    /* 平均色，和按「鲜艳 × 亮」加权的主色 */
    float m[3] = {0, 0, 0}, w[3] = {0, 0, 0}, wsum = 1e-6f;
    for (int i = 0; i < n; i++) {
        const uint8_t *c = &rgb[i * 3];
        float mx = fmaxf(c[0], fmaxf(c[1], c[2])) / 255.0f, mn = fminf(c[0], fminf(c[1], c[2])) / 255.0f;
        float k = (mx - mn) * mx;
        for (int j = 0; j < 3; j++) { m[j] += c[j] / 255.0f / n; w[j] += k * c[j]; }
        wsum += k;
    }
    uint8_t dom[3];
    for (int j = 0; j < 3; j++) { g->cover_mean[j] = m[j]; dom[j] = (uint8_t)clampf(w[j] / wsum, 0, 255); }
    g->cover_hue = hue_of(dom);
    if (!g->has_cover) {                     /* 第一张：整球先铺一层暗暗的平均色，免得一开始是黑的 */
        for (int r = 0; r < GLOBE_MELT_H; r++)
            for (int c = 0; c < GLOBE_MELT_W; c++)
                for (int j = 0; j < 3; j++) g->melt[r][c][j] = m[j] * 0.6f;
    }
    g->has_cover = 1;
}

/* 封面上 (u, v)（0–1，v = 0 在上）的颜色，换歌时新旧两张渐变 */
static void cover_texel(const globe_t *g, float u, float v, float rgb[3]) {
    float fx = clampf(u * GLOBE_COVER_N - 0.5f, 0, GLOBE_COVER_N - 1.001f);
    float fy = clampf(v * GLOBE_COVER_N - 0.5f, 0, GLOBE_COVER_N - 1.001f);
    int x0 = (int)fx, y0 = (int)fy;
    float ax = fx - x0, ay = fy - y0;
    float swap = (float)g->cover_swap_ms / GLOBE_COVER_SWAP_MS;
    for (int j = 0; j < 3; j++) {
        float a = 0, b = 0;
        for (int dy = 0; dy < 2; dy++)
            for (int dx = 0; dx < 2; dx++) {
                float wgt = (dx ? ax : 1 - ax) * (dy ? ay : 1 - ay);
                int idx = ((y0 + dy) * GLOBE_COVER_N + x0 + dx) * 3 + j;
                a += wgt * g->cover[idx];
                b += wgt * g->cover_old[idx];
            }
        rgb[j] = (a * (1 - swap) + b * swap) / 255.0f;
    }
}

static float wrap180(float d) {
    d = fmodf(d + 180.0f, 360.0f);
    return d < 0 ? d + 180.0f : d - 180.0f;
}

/* 球面上一点（方位角、极角，度）落在封面的哪里；返回封面在这一点「有多实」（边上半格软过渡），不在封面上返回 0 */
static float cover_uv(const globe_t *g, float az, float polar, float *u, float *v) {
    float s = sinf(polar * DEG);
    float dx = wrap180(az - g->cover_az) * fmaxf(s, 0.2f) / fmaxf(sinf(GLOBE_COVER_POLAR_DEG * DEG), 0.2f);
    float dy = polar - GLOBE_COVER_POLAR_DEG;
    *u = 0.5f + dx / (2 * GLOBE_COVER_HALF_DEG);
    *v = 0.5f + dy / (2 * GLOBE_COVER_HALF_DEG);
    float edge = 0.5f / GLOBE_COVER_N * 2;
    float k = clampf(fminf(fminf(*u, 1 - *u), fminf(*v, 1 - *v)) / edge + 0.5f, 0, 1);
    return k;
}

/* 每列往下淌的快慢不一样（像蜡、像颜料），用一个固定的伪随机 */
static float drip_speed(int col) {
    uint32_t h = (uint32_t)col * 2654435761u;
    h ^= h >> 15;
    return 0.55f + 0.9f * (float)(h % 1000) / 1000.0f;
}

/* 融化：封面盖住的格子染成封面的颜色 → 整张图往下淌 → 左右慢慢晕开 → 时间长了褪成封面平均色（暗） */
static void melt_tick(globe_t *g, uint32_t dt_ms) {
    float dt = dt_ms / 1000.0f;
    static float tmp[GLOBE_MELT_H][GLOBE_MELT_W][3];
    const float cell_az = 360.0f / GLOBE_MELT_W;
    float paint = 1 - expf(-dt / 0.25f);
    for (int r = 0; r < GLOBE_MELT_H; r++) {
        float polar = (r + 0.5f) * GLOBE_ROW_DEG;
        for (int c = 0; c < GLOBE_MELT_W; c++) {
            float u, v, rgb[3];
            float k = cover_uv(g, (c + 0.5f) * cell_az - 180.0f, polar, &u, &v);
            if (k <= 0) continue;
            cover_texel(g, u, v, rgb);
            for (int j = 0; j < 3; j++) g->melt[r][c][j] += (rgb[j] - g->melt[r][c][j]) * paint * k;
        }
    }
    /* 往下淌：越往下越快（重力），上面补进来的是暗暗的平均色 */
    for (int c = 0; c < GLOBE_MELT_W; c++) {
        float sp = drip_speed(c);
        for (int r = 0; r < GLOBE_MELT_H; r++) {
            float rows = dt * sp * (0.8f + 2.2f * r / GLOBE_MELT_H);          /* 每秒淌 0.4–2.8 格 */
            float src = r - rows;
            int r0 = (int)floorf(src);
            float a = src - r0;
            for (int j = 0; j < 3; j++) {
                float top = g->cover_mean[j] * 0.6f;
                float c0 = r0 < 0 ? top : g->melt[r0][c][j];
                float c1 = r0 + 1 < 0 ? top : g->melt[r0 + 1][c][j];
                tmp[r][c][j] = c0 * (1 - a) + c1 * a;
            }
        }
    }
    /* 左右晕开（越往下越开），再慢慢褪成平均色 */
    float fade = 1 - expf(-dt / 14.0f);
    for (int r = 0; r < GLOBE_MELT_H; r++) {
        float blur = clampf(dt * (0.6f + 2.4f * r / GLOBE_MELT_H), 0, 0.45f);
        for (int c = 0; c < GLOBE_MELT_W; c++) {
            int cl = (c + GLOBE_MELT_W - 1) % GLOBE_MELT_W, cr = (c + 1) % GLOBE_MELT_W;
            for (int j = 0; j < 3; j++) {
                float x = tmp[r][c][j] * (1 - blur) + (tmp[r][cl][j] + tmp[r][cr][j]) * 0.5f * blur;
                g->melt[r][c][j] = x + (g->cover_mean[j] * 0.6f - x) * fade;
            }
        }
    }
}

static void melt_sample(const globe_t *g, float az, float polar, float rgb[3]) {
    float fc = (az + 180.0f) / (360.0f / GLOBE_MELT_W) - 0.5f;
    float fr = clampf(polar / GLOBE_ROW_DEG - 0.5f, 0, GLOBE_MELT_H - 1.001f);
    int c0 = (int)floorf(fc), r0 = (int)fr;
    float ac = fc - c0, ar = fr - r0;
    c0 = (c0 % GLOBE_MELT_W + GLOBE_MELT_W) % GLOBE_MELT_W;
    int c1 = (c0 + 1) % GLOBE_MELT_W;
    for (int j = 0; j < 3; j++)
        rgb[j] = (g->melt[r0][c0][j] * (1 - ac) + g->melt[r0][c1][j] * ac) * (1 - ar)
               + (g->melt[r0 + 1][c0][j] * (1 - ac) + g->melt[r0 + 1][c1][j] * ac) * ar;
}

void globe_boot(globe_t *g) {
    g->off = g->shutting = 0;
    g->rest = 0;
    g->rest_mix = 0;
    g->booting = 1;
    g->boot_ms = 0;
    g->awake = 1;
    g->eyes = 0;
    face_set(&g->face, FACE_CALM);
    face_set_gaze(&g->face, 0, 0);
    g->face.blink_in_ms = 60000;               /* 动画里自己安排眨眼 */
}

static float ease(float u) {                   /* 慢进慢出 */
    u = u < 0 ? 0 : u > 1 ? 1 : u;
    return u * u * (3 - 2 * u);
}

void globe_shutdown(globe_t *g) {
    if (g->off || g->shutting) return;
    g->booting = 0;
    g->shutting = 1;
    g->shut_ms = 0;
    g->mode = g->prev_mode = GLOBE_FACE;       /* 氛围灯、音乐一起收掉 */
    g->mode_fade_ms = 0;
    g->window = 0;
    g->face.blink_in_ms = 60000;
    face_set_talk(&g->face, 0);
    face_set_gaze(&g->face, 0, 0);
}

void globe_rest(globe_t *g, int on) { g->rest = on ? 1 : 0; }

/* 开机：眨眼、左右看看都按时间表来 */
static void boot_tick(globe_t *g, uint32_t dt_ms) {
    uint32_t t0 = g->boot_ms, t1 = g->boot_ms + dt_ms;
    g->boot_ms = t1;
#define AT(ms) (t0 < (ms) && t1 >= (ms))
    if (AT(4900)) g->face.blink_in_ms = 1;
    if (AT(5300)) face_set_gaze(&g->face, -2.0f, 0);
    if (AT(5700)) face_set_gaze(&g->face, 2.0f, 0);
    if (AT(6100)) face_set_gaze(&g->face, 0, 0);
#undef AT
    if (t1 >= GLOBE_BOOT_MS) {
        g->booting = 0;
        g->face.blink_in_ms = 3000;
    }
}

static float approach(float v, float target, float step) {
    return v < target ? fminf(target, v + step) : fmaxf(target, v - step);
}

void globe_tick(globe_t *g, uint32_t dt_ms) {
    if (g->booting) boot_tick(g, dt_ms);
    if (g->shutting) {
        g->shut_ms += dt_ms;
        if (g->shut_ms >= GLOBE_SHUTDOWN_MS) { g->shutting = 0; g->off = 1; g->awake = 0; g->eyes = 0; }
    }
    g->rest_mix = approach(g->rest_mix, g->rest ? 1.0f : 0.0f, (float)dt_ms / 1200.0f);
    face_tick(&g->face, dt_ms);
    g->t_ms += dt_ms;
    g->mode_fade_ms = dt_ms >= g->mode_fade_ms ? 0 : g->mode_fade_ms - dt_ms;
    g->beat *= expf(-(float)dt_ms / 180.0f);
    g->music_hue = fmodf(g->music_hue + dt_ms * 0.012f, 360.0f);     /* 30 秒转一圈色相 */
    if (g->has_cover && (g->mode == GLOBE_COVER || g->prev_mode == GLOBE_COVER)) {
        g->cover_az = wrap180(g->cover_az + dt_ms * 0.36f / GLOBE_COVER_TURN_S);     /* 360° / 转一圈的秒数 */
        g->cover_swap_ms = dt_ms >= g->cover_swap_ms ? 0 : g->cover_swap_ms - dt_ms;
        melt_tick(g, dt_ms);
    }
    int scene = g->mode != GLOBE_FACE;
    g->window = approach(g->window, g->awake && scene ? 1.0f : 0.0f, (float)dt_ms / GLOBE_WINDOW_MS);
    g->eyes = approach(g->eyes, g->awake ? 1.0f : 0.0f, (float)dt_ms / 300.0f);
    if (g->booting) g->eyes = g->boot_ms >= GLOBE_BOOT_OPEN_MS ? 1.0f : 0.0f;    /* 开机时眼睛怎么出现由下面的「睁开」决定 */
    if (g->shutting) g->eyes = 1.0f;                                               /* 关机时眼睛由「闭上」决定 */
}

/* 开机、关机动画用的三种光（人眼亮度 0–1）：
 * 光带：u = 0 在碗沿一整圈，u = 1 收拢到眼睛的高度、只剩正前方一小段；光点：两眼中间半径 r 度的一团；
 * 眼睛露出多少：从中线往上下睁开到 rows 行 */
static float pour_light(const globe_led_info_t *L, float u) {
    float bottom = GLOBE_ROWS * GLOBE_ROW_DEG;
    float band_p = bottom + (GLOBE_FACE_POLAR_DEG - bottom) * u;
    float az = atan2f(L->x, L->z) * 180.0f / PI;
    float spread = expf(-powf(az / (180.0f * powf(1 - u, 1.5f) + 10.0f), 2));
    float ring = expf(-powf((L->polar - band_p) / 7.0f, 2)) * spread;
    float trail = L->polar > band_p ? 0.25f * expf(-(L->polar - band_p) / 12.0f) * (1 - u) * spread : 0;
    return 0.5f * ring + trail;
}

static float dot_light(const globe_led_info_t *L, float r) { return 0.75f * expf(-powf(L->front / r, 2)); }

static float eye_reveal(const globe_led_info_t *L, float rows) {
    return clampf(rows - fabsf(L->gv - 12.0f) + 0.5f, 0, 1) * clampf(rows * 2.0f, 0, 1);   /* rows = 0 时中线也是黑的 */
}

/* 开机：光流进来 → 光点呼吸 → 睁开一半停一下 → 完全睁开 */
static float boot_light(const globe_t *g, const globe_led_info_t *L, float *reveal) {
    float t = (float)g->boot_ms, v = 0;
    if (t >= GLOBE_BOOT_POUR_MS && t < GLOBE_BOOT_DOT_MS + 200) {
        float u = ease((t - GLOBE_BOOT_POUR_MS) / (GLOBE_BOOT_DOT_MS - GLOBE_BOOT_POUR_MS));
        float in = ease((t - GLOBE_BOOT_POUR_MS) / 300.0f), out = 1 - ease((t - GLOBE_BOOT_DOT_MS) / 200.0f);
        v = pour_light(L, u) * in * out;
    }
    if (t >= GLOBE_BOOT_DOT_MS - 150) {
        float k = (t - GLOBE_BOOT_DOT_MS) / 1000.0f;
        float r = 4.5f + 2.0f * sinf(PI * clampf(k / 0.5f, 0, 1));
        float env = ease((t - GLOBE_BOOT_DOT_MS + 150) / 250.0f) * (1 - ease((t - GLOBE_BOOT_OPEN_MS - 100) / 500.0f));
        v = fmaxf(v, dot_light(L, r) * env);
    }
    float rows = 2.4f * ease((t - GLOBE_BOOT_OPEN_MS) / 500.0f)                 /* 先睁开一半…… */
               + 3.6f * ease((t - GLOBE_BOOT_OPEN_MS - 700) / 700.0f);          /* ……停一下，再完全睁开 */
    *reveal = eye_reveal(L, rows);
    return v;
}

/* 关机：开机倒过来——慢慢闭眼 → 收成光点 → 光沉回碗沿 */
static float shutdown_light(const globe_t *g, const globe_led_info_t *L, float *reveal) {
    float t = (float)g->shut_ms, v = 0;
    *reveal = eye_reveal(L, 6.0f * (1 - ease((t - 200) / 900.0f)));
    if (t >= 850 && t < 1800) {
        float env = ease((t - 850) / 250.0f) * (1 - ease((t - 1450) / 300.0f));
        v = dot_light(L, 5.5f - 1.5f * ease((t - 1100) / 500.0f)) * env;
    }
    if (t >= 1400 && t < 2900) {
        float u = 1 - ease((t - 1450) / 1200.0f);
        float in = ease((t - 1400) / 250.0f), out = 1 - ease((t - 2500) / 400.0f);
        v = fmaxf(v, pour_light(L, u) * in * out);
    }
    return v;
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
    if (m == GLOBE_COVER && g->has_cover) {
        /* 封面：贴在球上转；其他地方是从封面上融化下来的颜色（暗一些，封面自己像被照亮的一张画）。跟着节拍轻轻一亮 */
        float az = atan2f(L->x, L->z) / DEG, u, v, cov[3];
        melt_sample(g, az, L->polar, rgb);
        for (int i = 0; i < 3; i++) rgb[i] *= 0.85f;
        float k = cover_uv(g, az, L->polar, &u, &v);
        if (k > 0) {
            cover_texel(g, u, v, cov);
            for (int i = 0; i < 3; i++) rgb[i] = rgb[i] * (1 - k) + cov[i] * k;
        }
        float pulse = 0.88f + 0.12f * g->beat;
        for (int i = 0; i < 3; i++) rgb[i] *= pulse;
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

/* 一颗灯的颜色：就是表情网格里对应那一格（一格 = 一颗灯）。眼睛那一段的灯正好落在格子中心；
 * 更靠上的几圈灯少一些、对不齐，就在左右两格之间平滑取值。 */
static void sample_face(const uint8_t *grid, float u, float v, float rgb[3]) {
    rgb[0] = rgb[1] = rgb[2] = 0;
    int row = (int)v;
    if (row < 0 || row >= FACE_GRID || u < -0.5f || u > FACE_GRID - 0.5f) return;
    int u0 = (int)floorf(u);
    float fu = u - u0;
    if (fu < 0.02f) fu = 0;                                  /* 对齐的那几圈：浮点误差当成正好在格子上 */
    if (fu > 0.98f) { fu = 0; u0++; }
    for (int du = 0; du < 2; du++) {
        int cu = u0 + du;
        float w = du ? fu : 1 - fu;
        if (cu < 0 || cu >= FACE_GRID || w <= 0) continue;
        const uint8_t *p = &grid[(row * FACE_GRID + cu) * 3];
        for (int i = 0; i < 3; i++) rgb[i] += w * p[i] / 255.0f;
    }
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
    int safety = face_is_safety(&g->face);
    float mix = g->mode_fade_ms ? (float)g->mode_fade_ms / GLOBE_MODE_FADE_MS : 0;   /* 旧模式还占多少 */
#define IS_MUSIC(m) ((m) == GLOBE_MUSIC || (m) == GLOBE_COVER)
    float music_w = (IS_MUSIC(g->mode) ? 1 - mix : 0) + (IS_MUSIC(g->prev_mode) ? mix : 0);
    /* 眼睛的颜色：放歌时用音乐此刻的主色（有封面就用封面的主色），避开安全色；安全表情永远用自己的颜色 */
    float tint[3];
    hsv(globe_eye_hue(g->mode == GLOBE_COVER && g->has_cover ? g->cover_hue : g->music_hue), 0.65f, 1, tint);
    float tint_w = safety ? 0 : music_w * g->window;
    float radius = g->window * (GLOBE_FACE_HALF_DEG + 8) - 8;             /* 窗口半径（度），边缘 8° 软过渡 */
    float duck = 1 - 0.35f * g->window;                                   /* 被叫到时音乐声音变小，灯也收一点 */
    float scale = g->brightness / 255.0f;
    /* 休息：眼睛暗到 6–20%，6 秒一呼一吸 */
    float breath = 0.06f + 0.14f * (0.5f - 0.5f * cosf(2 * PI * (g->t_ms % 6000) / 6000.0f));
    float rest_k = 1 - g->rest_mix * (1 - breath);
    if (g->off) {
        for (int i = 0; i < GLOBE_TOTAL * 3; i++) out[i] = 0;
        return;
    }
    for (int k = 0; k < GLOBE_TOTAL; k++) {
        const globe_led_info_t *L = &GLOBE_LEDS[k];
        float a[3], b[3], c[3];
        scene_color(g, g->mode, L, a);
        if (mix > 0) {
            scene_color(g, g->prev_mode, L, b);
            for (int i = 0; i < 3; i++) a[i] = a[i] * (1 - mix) + b[i] * mix;
        }
        float hole = clampf((L->front - radius) / 8.0f, 0, 1) * duck;
        float face[3] = {0, 0, 0}, reveal = 1;
        if (g->booting || g->shutting) {
            static const float EYE[3] = {0x56 / 255.0f, 0xDE / 255.0f, 0xFF / 255.0f};
            float v = g->booting ? boot_light(g, L, &reveal) : shutdown_light(g, L, &reveal);
            for (int i = 0; i < 3; i++) a[i] = fmaxf(a[i], v * EYE[i]);
            hole = 1;
        }
        if (L->front < GLOBE_FACE_HALF_DEG && g->eyes > 0 && reveal > 0) {
            sample_face(grid, L->gu, L->gv, face);
            for (int i = 0; i < 3; i++) face[i] *= reveal;
            if (tint_w > 0) {
                float lum = fmaxf(face[0], fmaxf(face[1], face[2]));
                for (int i = 0; i < 3; i++) face[i] = face[i] * (1 - tint_w) + lum * tint[i] * tint_w;
            }
        }
        for (int i = 0; i < 3; i++) {
            float s = a[i] * hole;
            c[i] = s * s * sqrtf(s) /* ≈ s^2.5：人眼亮度 → 灯珠占空比 */ + face[i] * g->eyes * rest_k;
            out[k * 3 + i] = (uint8_t)(clampf(c[i] * scale, 0, 1) * 255.0f + 0.5f);
        }
    }
    /* 功耗上限：超了就整体按比例调暗 */
    int scene = g->mode != GLOBE_FACE || mix > 0;
    uint32_t cap = scene ? GLOBE_CAP_SCENE_MW : GLOBE_CAP_FACE_MW;
    if (g->budget_mw && g->budget_mw < cap) cap = g->budget_mw;      /* 电不够（挂坠在充电、电机在转）时灯让路 */
    uint32_t mw = globe_power_mw(out);
    if (mw > cap) {
        uint32_t k = (uint32_t)((uint64_t)cap * 65536 / mw);
        for (int i = 0; i < GLOBE_TOTAL * 3; i++) out[i] = (uint8_t)((out[i] * k) >> 16);
    }
}
