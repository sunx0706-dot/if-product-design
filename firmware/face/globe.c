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
    g->night_dim = 1;
    g->standby = STANDBY_CLOCK;
    g->next_min = -1;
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
    for (int i = 0; i < GLOBE_BANDS; i++) {
        float v = levels[i] / 255.0f;
        g->bands[i] += (v - g->bands[i]) * (v > g->bands[i] ? 0.6f : 0.15f);   /* 起得快、落得慢 */
    }
    /* 找拍子（和网页预览一样的思路）：鼓点一敲，很多频段同时「新冒出来」能量。
     * 每段算比上一帧多出来多少（换成线性能量，低音两段算两倍），加起来 = 这一帧的「冒头量」；
     * 比这首歌最近一秒的平常冒头量高出一截、又占得到此刻音量的一定比例，就是一拍。
     * 跟歌自己比：混音很满、低音一直顶着的流行歌也认得出，没有鼓的慢歌不会乱闪。
     * levels 按 dB 来：0 = -90 dB，255 = -12 dB（球里做频谱时就这么换算）。 */
    float flux = 0, total = 1e-9f;
    for (int i = 0; i < GLOBE_BANDS; i++) {
        float amp = powf(10.0f, (levels[i] / 255.0f * 78.0f - 78.0f) / 20.0f), w = i < 2 ? 2.0f : 1.0f;
        float d = amp - g->band_amp[i];
        total += w * amp;
        if (d > 0) flux += w * d;
        g->band_amp[i] = amp;
    }
    float dt = g->last_levels_ms ? (float)(g->t_ms - g->last_levels_ms) : 20.0f;
    g->last_levels_ms = g->t_ms ? g->t_ms : 1;
    float sd = sqrtf(fmaxf(g->flux_var, 0));
    if (g->t_ms - g->last_beat_ms > 280 && flux > g->flux_avg + 1.5f * sd && flux > 1.6f * g->flux_avg && flux > 0.06f * total) {
        g->beat = 1;
        g->music_hue += 10;
        g->last_beat_ms = g->t_ms;
    }
    float k = 1 - expf(-fmaxf(dt, 1) / 1000.0f);                                       /* 约 1 秒的记性 */
    g->flux_avg += (flux - g->flux_avg) * k;
    g->flux_var += ((flux - g->flux_avg) * (flux - g->flux_avg) - g->flux_var) * k;
}

void globe_wake(globe_t *g, int on) { g->awake = on ? 1 : 0; }

/* ---------------- 专辑封面 ---------------- */

/* 封面 → 「颜色的海」：封面切成 4×4 块，每块的平均色 */
static void cover_sea(const uint8_t *rgb, float sea[GLOBE_SEA_N][GLOBE_SEA_N][3]) {
    const int b = GLOBE_COVER_N / GLOBE_SEA_N;
    for (int r = 0; r < GLOBE_SEA_N; r++)
        for (int c = 0; c < GLOBE_SEA_N; c++)
            for (int j = 0; j < 3; j++) {
                float sum = 0;
                for (int y = 0; y < b; y++)
                    for (int x = 0; x < b; x++) sum += rgb[((r * b + y) * GLOBE_COVER_N + c * b + x) * 3 + j];
                sea[r][c][j] = sum / (b * b) / 255.0f;
            }
    /* 暗的颜色按原来的色调提亮（最亮的通道至少到 0.4 + 0.6 × 原来），深色封面化成的海也不发黑 */
    for (int r = 0; r < GLOBE_SEA_N; r++)
        for (int c = 0; c < GLOBE_SEA_N; c++) {
            float mx = fmaxf(fmaxf(sea[r][c][0], sea[r][c][1]), fmaxf(sea[r][c][2], 0.02f)), k = (0.4f + 0.6f * mx) / mx;
            for (int j = 0; j < 3; j++) sea[r][c][j] = fminf(1, sea[r][c][j] * k);
        }
}

/* 头盔窗口只有 10×10 颗灯：封面先按面积缩成 10×10（一颗灯正好一格，不再在格子之间插值糊开），
 * 再锐化一下、把明暗拉开、颜色提鲜——小图上轮廓和色块才看得清 */
static void cover_small(const uint8_t *src, uint8_t *dst) {
    const int N = GLOBE_COVER_N, M = GLOBE_HCOV_N;
    const float k = (float)N / M;
    float a[GLOBE_HCOV_N * GLOBE_HCOV_N][3];
    for (int y = 0; y < M; y++)
        for (int x = 0; x < M; x++) {
            float s[3] = {0, 0, 0}, ws = 0;
            for (int ty = (int)(y * k); ty < N && ty < (y + 1) * k; ty++)
                for (int tx = (int)(x * k); tx < N && tx < (x + 1) * k; tx++) {
                    float wy = fminf(ty + 1, (y + 1) * k) - fmaxf(ty, y * k), wx = fminf(tx + 1, (x + 1) * k) - fmaxf(tx, x * k);
                    if (wx <= 0 || wy <= 0) continue;
                    for (int j = 0; j < 3; j++) s[j] += wx * wy * src[(ty * N + tx) * 3 + j];
                    ws += wx * wy;
                }
            for (int j = 0; j < 3; j++) a[y * M + x][j] = s[j] / ws / 255.0f;
        }
    float b[GLOBE_HCOV_N * GLOBE_HCOV_N][3], lo = 1, hi = 0;
    for (int y = 0; y < M; y++)                                                    /* 锐化：减掉一点周围的平均 */
        for (int x = 0; x < M; x++) {
            float m[3] = {0, 0, 0};
            int n = 0;
            for (int dy = -1; dy <= 1; dy++)
                for (int dx = -1; dx <= 1; dx++) {
                    int yy = y + dy, xx = x + dx;
                    if ((dx || dy) && yy >= 0 && yy < M && xx >= 0 && xx < M) {
                        for (int j = 0; j < 3; j++) m[j] += a[yy * M + xx][j];
                        n++;
                    }
                }
            for (int j = 0; j < 3; j++) b[y * M + x][j] = clampf(a[y * M + x][j] + 0.6f * (a[y * M + x][j] - m[j] / n), 0, 1);
            float l = 0.3f * b[y * M + x][0] + 0.59f * b[y * M + x][1] + 0.11f * b[y * M + x][2];
            lo = fminf(lo, l);
            hi = fmaxf(hi, l);
        }
    float gain = fminf(1.0f / fmaxf(hi - lo, 0.05f), 1.8f);                       /* 明暗拉开（最多 1.8 倍，灰蒙蒙的封面也不会被拉爆） */
    for (int i = 0; i < M * M; i++) {
        float l = 0.3f * b[i][0] + 0.59f * b[i][1] + 0.11f * b[i][2];
        float nl = clampf((l - lo) * gain, 0, 1);
        for (int j = 0; j < 3; j++) {
            float c = l + 1.3f * (b[i][j] - l);                                         /* 提鲜 */
            c = c - l + nl;
            dst[i * 3 + j] = (uint8_t)(clampf(c, 0, 1) * 255.0f + 0.5f);
        }
    }
}

void globe_set_cover(globe_t *g, const uint8_t rgb[GLOBE_COVER_N * GLOBE_COVER_N * 3]) {
    const int n = GLOBE_COVER_N * GLOBE_COVER_N;
    if (g->has_cover) {
        memcpy(g->cover_old, g->cover, sizeof(g->cover));
        memcpy(g->sea_old, g->sea, sizeof(g->sea));
        memcpy(g->hcov_old, g->hcov, sizeof(g->hcov));
        g->cover_swap_ms = GLOBE_COVER_SWAP_MS;
    }
    memcpy(g->cover, rgb, sizeof(g->cover));
    cover_sea(rgb, g->sea);
    cover_small(rgb, g->hcov);
    if (!g->has_cover) {
        memcpy(g->sea_old, g->sea, sizeof(g->sea));
        memcpy(g->hcov_old, g->hcov, sizeof(g->hcov));
    }
    /* 主色：按「鲜艳 × 亮」加权的平均（眼睛用它） */
    float w[3] = {0, 0, 0}, wsum = 1e-6f;
    for (int i = 0; i < n; i++) {
        const uint8_t *c = &rgb[i * 3];
        float mx = fmaxf(c[0], fmaxf(c[1], c[2])) / 255.0f, mn = fminf(c[0], fminf(c[1], c[2])) / 255.0f;
        float k = (mx - mn) * mx;
        for (int j = 0; j < 3; j++) w[j] += k * c[j];
        wsum += k;
    }
    uint8_t dom[3];
    for (int j = 0; j < 3; j++) dom[j] = (uint8_t)clampf(w[j] / wsum, 0, 255);
    g->cover_hue = hue_of(dom);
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

static int helmet_where(const globe_led_info_t *L, float *u, float *v);

static float wrap180(float d) {
    d = fmodf(d + 180.0f, 360.0f);
    return d < 0 ? d + 180.0f : d - 180.0f;
}

/* 球面上一点（方位角、极角，度）落在封面的哪里；返回封面在这一点「有多实」（边上 4 格软过渡），不在封面上返回 0 */
static float cover_uv(const globe_t *g, float az, float polar, float *u, float *v) {
    float s = sinf(polar * DEG);
    float dx = wrap180(az - g->cover_az) * fmaxf(s, 0.2f) / fmaxf(sinf(GLOBE_COVER_POLAR_DEG * DEG), 0.2f);
    float dy = polar - GLOBE_COVER_POLAR_DEG;
    *u = 0.5f + dx / (2 * GLOBE_COVER_HALF_DEG);
    *v = 0.5f + dy / (2 * GLOBE_COVER_HALF_DEG);
    float edge = 4.0f / GLOBE_COVER_N;
    float k = clampf(fminf(fminf(*u, 1 - *u), fminf(*v, 1 - *v)) / edge + 0.3f, 0, 1);
    return k;
}

/* 颜色的海：整球都是封面的颜色（封面的 4×4 块平均色，绕球一圈、从上到下铺开），
 * 慢慢流动、起伏，像封面化成了一片海；换歌时整片海渐变成新封面的颜色 */
static float smooth01(float x) { return x * x * (3 - 2 * x); }

static void sea_color(const globe_t *g, float az, float polar, float rgb[3]) {
    float t = g->t_ms / 1000.0f;
    float tm = g->accessory == GLOBE_ACC_HELMET ? 0.0f : t;   /* 戴着头盔：海不漂（封面固定在窗口里，两边的颜色也别转），只留一起一伏 */
    float u = az / 360.0f + 0.5f, v = clampf(polar / (GLOBE_ROWS * GLOBE_ROW_DEG), 0, 1);
    /* 流动：海面整体慢慢往封面相反的方向漂，再加两层慢慢扭动的波 */
    u += -tm / 150.0f + 0.07f * sinf(2 * PI * (v * 1.3f + tm / 23.0f)) + 0.04f * sinf(2 * PI * (v * 2.7f - tm / 17.0f));
    v += 0.09f * sinf(2 * PI * (u * 2.0f + tm / 31.0f));
    float fu = u * GLOBE_SEA_N, fv = clampf(v * (GLOBE_SEA_N - 1), 0, GLOBE_SEA_N - 1.001f);
    fu -= floorf(fu / GLOBE_SEA_N) * GLOBE_SEA_N;                  /* 绕一圈接起来 */
    int c0 = (int)fu, r0 = (int)fv;
    float a = smooth01(fu - c0), b = smooth01(fv - r0);
    int c1 = (c0 + 1) % GLOBE_SEA_N;
    float swap = (float)g->cover_swap_ms / GLOBE_COVER_SWAP_MS;
    float swell = 0.82f + 0.18f * sinf(2 * PI * (u * 3 + v * 2 - t / 9.0f));   /* 海面一起一伏 */
    for (int j = 0; j < 3; j++) {
        float n = (g->sea[r0][c0][j] * (1 - a) + g->sea[r0][c1][j] * a) * (1 - b)
                + (g->sea[r0 + 1][c0][j] * (1 - a) + g->sea[r0 + 1][c1][j] * a) * b;
        float o = (g->sea_old[r0][c0][j] * (1 - a) + g->sea_old[r0][c1][j] * a) * (1 - b)
                + (g->sea_old[r0 + 1][c0][j] * (1 - a) + g->sea_old[r0 + 1][c1][j] * a) * b;
        rgb[j] = (n * (1 - swap) + o * swap) * swell;
    }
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

/* ---------------- 待机时钟 + 天气、日出、进度光带、做饭步骤 ---------------- */

void globe_set_clock(globe_t *g, int hh, int mm) {
    g->clock_valid = hh >= 0;
    if (hh >= 0) { g->clock_hh = (uint8_t)(hh % 24); g->clock_mm = (uint8_t)(mm % 60); }
}

void globe_set_weather(globe_t *g, weather_t w, int temp_c, int night) {
    g->weather = w;
    g->temp_c = (int8_t)clampf((float)temp_c, -99, 99);
    g->night = night ? 1 : 0;
}

void globe_set_standby(globe_t *g, standby_style_t st) { g->standby = st; }
void globe_set_near(globe_t *g, int near) { g->near = near ? 1 : 0; }
void globe_set_next_event(globe_t *g, int minutes) { g->next_min = minutes < 0 ? -1 : minutes; }
void globe_set_sunrise(globe_t *g, float progress) { g->sunrise = clampf(progress, 0, 1); }

void globe_set_band(globe_t *g, band_kind_t kind, float left) {
    g->band = kind;
    g->band_left = clampf(left, 0, 1);
}

void globe_band_flash(globe_t *g) { g->band_flash = 1; }

void globe_set_steps(globe_t *g, int step, int steps) {
    g->steps = (uint8_t)(steps < 0 ? 0 : steps > 30 ? 30 : steps);
    g->step = (uint8_t)(step < 0 ? 0 : step > g->steps ? g->steps : step);
}

/* 5×7 的数字，每行一个字节，低 5 位，高位在左；后面是负号、度、小日历 */
static const uint8_t FONT57[13][7] = {
    {0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E}, {0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E},
    {0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F}, {0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E},
    {0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02}, {0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E},
    {0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E}, {0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08},
    {0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E}, {0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C},
    {0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00}, {0x0C, 0x12, 0x12, 0x0C, 0x00, 0x00, 0x00},
    {0x0A, 0x1F, 0x11, 0x15, 0x11, 0x1F, 0x00},   /* 12：小日历（下一个日程） */
};

/* 时钟只能放在灯最密的那几圈（每圈 96 颗、正好对上表情网格的第 8–18 行），放不下上下两行字，
 * 所以气温和时钟在同一个位置轮流：12 秒里 9 秒是时钟，约 3 秒是气温（中间渐变）。天气的样子一直画在球顶上。
 * 学 HomeView 按远近换：没人、人在远处 → 只显示时钟（字更亮、天气更淡，远远一眼看清几点）；
 * 有人在近处 → 时钟、气温轮流，1 小时 40 分以内有日程再加一段「小日历 + 还有几分钟」。 */
#define CLOCK_ROW 8                   /* 字的上沿在表情网格第几行（7 行高） */
#define CLOCK_CYCLE_MS 12000
#define CLOCK_TEMP_FROM 8800          /* 一轮里从第几毫秒开始换成气温 */
#define CLOCK_TEMP_TO 11800
#define CLOCK_NEXT_FROM 7000          /* 有日程要显示时：气温挪到 7.0–9.4 秒，日程 9.4–11.8 秒 */
#define CLOCK_NEXT_SPLIT 9400

/* 一串字（数字 0–9，10 负号，11 度，-1 冒号）居中摆，(col, row) 这一格是不是笔画 */
static int text_cell(const int *glyph, int n, int col, int row) {
    int w = 0;
    for (int i = 0; i < n; i++) w += (glyph[i] < 0 ? 1 : 5) + (i + 1 < n);
    int x = col - (16 - (w + 1) / 2), r = row - CLOCK_ROW;
    if (r < 0 || r >= 7 || x < 0 || x >= w) return 0;
    for (int i = 0; i < n; i++) {
        int gw = glyph[i] < 0 ? 1 : 5;
        if (x < gw) return glyph[i] < 0 ? (r == 2 || r == 4) : (FONT57[glyph[i]][r] >> (4 - x)) & 1;
        x -= gw + 1;
        if (x < 0) return 0;
    }
    return 0;
}

static float window01(float ph, float from, float to) {
    return clampf((ph - from) / 400.0f, 0, 1) * clampf((to - ph) / 400.0f, 0, 1);
}

/* 时钟、气温、下一个日程各显示多少（0–1）；远处的样子（near_mix = 0）只有时钟 */
static void clock_weights(const globe_t *g, float *clock, float *temp, float *next) {
    float ph = (float)(g->t_ms % CLOCK_CYCLE_MS);
    int has_t = g->weather != WEATHER_NONE, has_n = g->next_min >= 0 && g->next_min <= 99;
    float tw = 0, nw = 0;
    if (has_n) {
        nw = window01(ph, has_t ? CLOCK_NEXT_SPLIT : CLOCK_TEMP_FROM, CLOCK_TEMP_TO);
        tw = has_t ? window01(ph, CLOCK_NEXT_FROM, CLOCK_NEXT_SPLIT) : 0;
    } else if (has_t) {
        tw = window01(ph, CLOCK_TEMP_FROM, CLOCK_TEMP_TO);
    }
    *temp = tw * g->near_mix;
    *next = nw * g->near_mix;
    *clock = 1 - *temp - *next;
}

static int clock_cell(const globe_t *g, int col, int row) {
    int d[5] = {g->clock_hh / 10, g->clock_hh % 10, -1, g->clock_mm / 10, g->clock_mm % 10};
    return text_cell(d, 5, col, row);
}

static int next_cell(const globe_t *g, int col, int row) {
    int m = g->next_min, glyph[3], n = 0;
    glyph[n++] = 12;
    if (m >= 10) glyph[n++] = m / 10;
    glyph[n++] = m % 10;
    return text_cell(glyph, n, col, row);
}

static int temp_cell(const globe_t *g, int col, int row) {
    int t = g->temp_c, glyph[4], n = 0;
    if (t < 0) { glyph[n++] = 10; t = -t; }
    if (t >= 10) glyph[n++] = t / 10;
    glyph[n++] = t % 10;
    glyph[n++] = 11;
    return text_cell(glyph, n, col, row);
}

/* 一个固定的伪随机 0–1 */
static float hash01(uint32_t k) {
    k ^= k >> 16; k *= 0x7feb352du; k ^= k >> 15; k *= 0x846ca68bu; k ^= k >> 16;
    return (float)(k & 0xFFFFFF) / 16777216.0f;
}

/* 天气画在球顶这片「天」上（越往下越淡），人眼亮度 0–1 */
static void weather_light(const globe_t *g, const globe_led_info_t *L, int k, float rgb[3]) {
    float t = g->t_ms / 1000.0f;
    float sky = clampf((78.0f - L->polar) / 55.0f, 0, 1);              /* 球顶 1 → 赤道附近 0 */
    float az = atan2f(L->x, L->z);
    rgb[0] = rgb[1] = rgb[2] = 0;
    if (sky <= 0 || g->weather == WEATHER_NONE) return;
    switch (g->weather) {
    case WEATHER_CLEAR:
        if (g->night) {                                                  /* 夜空：深蓝 + 一闪一闪的星星 */
            rgb[0] = 0.03f; rgb[1] = 0.05f; rgb[2] = 0.16f;
            if (hash01((uint32_t)k * 7919u) < 0.05f) {
                float tw = 0.5f + 0.5f * sinf(t * (1.3f + 2.0f * hash01((uint32_t)k)) + k);
                for (int i = 0; i < 3; i++) rgb[i] += 0.32f * tw;
            }
        } else {                                                         /* 晴天：淡蓝的天 + 前上方一团暖暖的太阳 */
            rgb[0] = 0.10f; rgb[1] = 0.22f; rgb[2] = 0.42f;
            float sun = expf(-powf(acosf(clampf(L->y * 0.82f + L->z * 0.57f, -1, 1)) / 0.38f, 2));
            rgb[0] += 0.55f * sun; rgb[1] += 0.42f * sun; rgb[2] += 0.15f * sun;
        }
        break;
    case WEATHER_CLOUDY: case WEATHER_FOG: {                            /* 云：一团团灰白慢慢飘；雾：整片灰白慢慢起伏 */
        float c = g->weather == WEATHER_FOG
                ? 0.55f + 0.15f * sinf(t * 0.4f + L->polar * 0.05f)
                : clampf(0.5f + 0.5f * (sinf(az * 3 + t * 0.12f + L->polar * 0.07f) * cosf(az * 2 - t * 0.08f + L->polar * 0.04f)), 0, 1);
        float base = g->night ? 0.12f : 0.22f;
        rgb[0] = base + 0.22f * c; rgb[1] = base + 0.23f * c; rgb[2] = base + 0.27f * c;
        break;
    }
    case WEATHER_RAIN: case WEATHER_STORM: {                            /* 雨：暗蓝灰的天，一条条雨丝往下落 */
        rgb[0] = 0.05f; rgb[1] = 0.08f; rgb[2] = 0.16f;
        int col = (int)((az / PI + 1) * 48);
        float speed = 55 + 30 * hash01((uint32_t)col * 31u);           /* 度 / 秒 */
        float head = fmodf(t * speed + 300 * hash01((uint32_t)col * 17u), 160.0f);
        float d = head - L->polar;
        if (d >= 0 && d < 14) { float v = (1 - d / 14) * 0.5f; rgb[0] += 0.4f * v; rgb[1] += 0.6f * v; rgb[2] += v; }
        if (g->weather == WEATHER_STORM) {                              /* 打雷：隔几秒整片天一闪 */
            float ph = fmodf(t, 7.3f);
            float flash = ph < 0.08f ? 1.0f : (ph > 0.18f && ph < 0.24f) ? 0.6f : 0;
            for (int i = 0; i < 3; i++) rgb[i] += 0.7f * flash;
        }
        break;
    }
    case WEATHER_SNOW: {                                                /* 雪：稀稀的白点慢慢飘下来，左右晃 */
        rgb[0] = 0.08f; rgb[1] = 0.09f; rgb[2] = 0.13f;
        int col = (int)((az / PI + 1) * 48);
        float speed = 9 + 6 * hash01((uint32_t)col * 13u);
        float head = fmodf(t * speed + 200 * hash01((uint32_t)col * 29u), 130.0f);
        float sway = 3 * sinf(t * 0.9f + col);
        float d = fabsf(head - L->polar + sway);
        if (d < 3) { float v = (1 - d / 3) * 0.6f; for (int i = 0; i < 3; i++) rgb[i] += v; }
        break;
    }
    default: break;
    }
    for (int i = 0; i < 3; i++) rgb[i] = fminf(rgb[i] * sky * 1.6f, 0.8f);   /* 隔着熏黑的球壳要亮一点才看得见 */
}

/* 日出：光从碗沿那一圈慢慢升起来，颜色从深红 → 橙 → 暖白，越来越亮 */
static void sunrise_light(float p, const globe_led_info_t *L, float rgb[3]) {
    float up = 1 - clampf(L->polar / (GLOBE_ROWS * GLOBE_ROW_DEG), 0, 1);   /* 碗沿 0 → 球顶 1 */
    float reach = p * 1.35f;                                                /* 光升到哪儿了 */
    float v = clampf((reach - up) / 0.35f, 0, 1) * (0.15f + 0.75f * p);
    float warm = clampf(p * 1.4f - up * 0.5f, 0, 1);                        /* 越到后面、越靠下越暖白 */
    rgb[0] = v;
    rgb[1] = v * (0.15f + 0.65f * warm);
    rgb[2] = v * (0.02f + 0.45f * warm * warm);
}

/* 进度光带：碗沿上方一圈，从正前方顺时针，还剩多少就亮多少；快到了慢慢闪；时间到了整圈闪 */
static void band_light(const globe_t *g, const globe_led_info_t *L, float rgb[3]) {
    rgb[0] = rgb[1] = rgb[2] = 0;
    if (g->band == BAND_NONE && g->band_flash <= 0) return;
    float lo = (GLOBE_ROWS - 3.5f) * GLOBE_ROW_DEG, hi = (GLOBE_ROWS - 1.5f) * GLOBE_ROW_DEG;   /* 第 24、25 圈（再往下会被碗沿挡住） */
    if (L->polar < lo || L->polar > hi) return;
    float frac = atan2f(L->x, L->z) / (2 * PI);
    if (frac < 0) frac += 1;                                            /* 正前方 0，往右转一圈到 1 */
    float hue = g->band == BAND_BREAK ? 130.0f : g->band == BAND_TIMER ? 270.0f : 193.0f;   /* 专注用眼睛的蓝，休息绿，计时器紫 */
    float v = 0;
    if (g->band != BAND_NONE) {
        float edge = clampf((g->band_left - frac) * 60.0f, 0, 1);       /* 末端软一点 */
        float pulse = g->band_left < 0.1f ? 0.7f + 0.3f * sinf(g->t_ms / 1000.0f * 2 * PI * 0.5f) : 1;
        v = 0.42f * edge * pulse + 0.05f;                                /* 走过的那段留一点底光 */
    }
    v = fmaxf(v, g->band_flash * (0.5f + 0.5f * sinf(g->band_flash * 40)));
    hsv(hue, 0.7f, v, rgb);
}

/* 做饭步骤：球顶一圈小点，做完的绿、当前这一步亮白慢慢呼吸、没做的暗暗的 */
static void steps_light(const globe_t *g, const globe_led_info_t *L, float rgb[3]) {
    rgb[0] = rgb[1] = rgb[2] = 0;
    if (!g->steps) return;
    if (L->polar < 7.5f * GLOBE_ROW_DEG || L->polar > 8.5f * GLOBE_ROW_DEG) return;      /* 第 8 圈（从正面看得到） */
    float frac = atan2f(L->x, L->z) / (2 * PI) + 0.5f / g->steps;
    if (frac < 0) frac += 1;
    if (frac >= 1) frac -= 1;
    float pos = frac * g->steps;
    int i = (int)pos;
    float in = fabsf(pos - i - 0.5f) < 0.3f ? 1 : 0;                    /* 每一段中间那几颗亮，段和段之间空开 */
    if (!in) return;
    if (i + 1 < g->step) { rgb[0] = 0.15f; rgb[1] = 0.6f; rgb[2] = 0.25f; }
    else if (i + 1 == g->step) { float b = 0.6f + 0.25f * sinf(g->t_ms / 1000.0f * 2 * PI * 0.4f); rgb[0] = rgb[1] = b; rgb[2] = b * 0.9f; }
    else { rgb[0] = rgb[1] = rgb[2] = 0.14f; }
}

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
    int show_clock = g->rest && g->standby != STANDBY_EYES && (g->clock_valid || g->standby == STANDBY_SKY) && g->night_dim >= 1;
    g->clock_mix = approach(g->clock_mix, show_clock ? 1.0f : 0.0f, (float)dt_ms / 1500.0f);
    g->near_mix = approach(g->near_mix, g->near ? 1.0f : 0.0f, (float)dt_ms / 800.0f);
    g->band_flash = approach(g->band_flash, 0, (float)dt_ms / 2500.0f);
    face_tick(&g->face, dt_ms);
    g->t_ms += dt_ms;
    g->mode_fade_ms = dt_ms >= g->mode_fade_ms ? 0 : g->mode_fade_ms - dt_ms;
    g->beat *= expf(-(float)dt_ms / 180.0f);
    g->music_hue = fmodf(g->music_hue + dt_ms * 0.012f, 360.0f);     /* 30 秒转一圈色相 */
    if (g->has_cover && (g->mode == GLOBE_COVER || g->prev_mode == GLOBE_COVER)) {
        if (g->accessory != GLOBE_ACC_HELMET)                                       /* 戴着头盔：封面固定在脸的窗口里，不转 */
            g->cover_az = wrap180(g->cover_az + dt_ms * 0.36f / GLOBE_COVER_TURN_S);     /* 360° / 转一圈的秒数 */
        g->cover_swap_ms = dt_ms >= g->cover_swap_ms ? 0 : g->cover_swap_ms - dt_ms;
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
/* 戴着头盔放歌：只有正面的窗口和下面一圈裙边露着。
 *   窗口：整个都是封面（高 = 窗口的高，宽一样，放在正中），两边淡进封面颜色的海；跟着节拍一亮。
 *         这首没有封面：8 根跳动的柱子。
 *   裙边：封面颜色的海（没封面就是音乐的颜色），跟着节拍闪。 */
static void helmet_texel(const globe_t *g, int x, int y, float rgb[3]) {
    float swap = (float)g->cover_swap_ms / GLOBE_COVER_SWAP_MS;
    int i = (y * GLOBE_HCOV_N + x) * 3;
    for (int j = 0; j < 3; j++) rgb[j] = (g->hcov[i + j] * (1 - swap) + g->hcov_old[i + j] * swap) / 255.0f;
}

static int helmet_music(const globe_t *g, globe_mode_t m, const globe_led_info_t *L, float rgb[3]) {
    float u = 0, v = 0, az = atan2f(L->x, L->z) / DEG;
    int w = helmet_where(L, &u, &v);
    rgb[0] = rgb[1] = rgb[2] = 0;
    if (!w) return 1;
    int cover = m == GLOBE_COVER && g->has_cover;
    float sea[3];
    if (cover) {
        sea_color(g, az, L->polar, sea);
        float l = 0.3f * sea[0] + 0.59f * sea[1] + 0.11f * sea[2];                 /* 封面很暗时，海也别黑成一片（不然窗口边上像黑边） */
        if (l < 0.22f) {
            float tint[3], k = (0.22f - l) / 0.22f * 0.7f;
            hsv(g->cover_hue, 0.65f, 0.4f, tint);
            for (int i = 0; i < 3; i++) sea[i] += (tint[i] - sea[i]) * k;
        }
    } else hsv(g->music_hue, 0.85f, 1, sea);
    if (!cover) {
        if (w == 2) {                                                              /* 没封面：裙边跟着节拍闪 */
            for (int i = 0; i < 3; i++) rgb[i] = sea[i] * (0.25f + 0.75f * g->beat);
            return 1;
        }
        float hb = clampf(1 - (L->polar - GLOBE_HELMET_WIN_TOP) / (GLOBE_HELMET_EDGE - GLOBE_HELMET_WIN_TOP), 0, 1);   /* 柱子从下往上跳 */
        int b = (int)clampf(u * GLOBE_BANDS, 0, GLOBE_BANDS - 0.001f);
        float level = clampf(powf(g->bands[b], 1.1f), 0, 1);
        int gap = fabsf(u * GLOBE_BANDS - b - 0.5f) > 0.38f;
        float val = gap ? 0 : hb < level - 0.06f ? 0.75f : hb < level + 0.03f ? 1.0f : 0.04f;
        hsv(g->music_hue + b * 14.0f, 0.8f, val, rgb);
        return 1;
    }
    /* 有封面：窗口和下面的裙边是一整块——封面在正中（10×10，一颗灯一格），
     * 往左右、往下都从封面边上的颜色慢慢化进封面颜色的海，同一个亮度、同一下节拍起伏，没有分界 */
    (void)v;
    float h = GLOBE_HELMET_EDGE - GLOBE_HELMET_WIN_TOP, mid = (GLOBE_HELMET_EDGE + GLOBE_HELMET_WIN_TOP) / 2;
    float cu = 0.5f + az * fmaxf(sinf(L->polar * DEG), 0.2f) / fmaxf(sinf(mid * DEG), 0.2f) / h;
    int ring = (int)lroundf(L->gv) + GLOBE_GRID_ROW0, row = ring - GLOBE_HCOV_RING0;
    float pulse = 0.82f + 0.18f * g->beat, cov[3];
    if (cu >= 0 && cu < 1 && row >= 0 && row < GLOBE_HCOV_N) {
        helmet_texel(g, (int)(cu * GLOBE_HCOV_N), row, cov);                   /* 一颗灯一格，不插值 */
        for (int i = 0; i < 3; i++) rgb[i] = cov[i] * pulse;
        return 1;
    }
    float dx = cu < 0 ? -cu : cu >= 1 ? cu - 1 : 0;                               /* 离封面多远（以封面宽为 1） */
    float dy = row >= GLOBE_HCOV_N ? (row - GLOBE_HCOV_N + 1) / (float)GLOBE_HCOV_N : row < 0 ? -row / (float)GLOBE_HCOV_N : 0;
    float melt = 0.9f * expf(-sqrtf(dx * dx + dy * dy) * 2.5f);
    helmet_texel(g, (int)clampf(cu * GLOBE_HCOV_N, 0, GLOBE_HCOV_N - 1), (int)clampf((float)row, 0, GLOBE_HCOV_N - 1), cov);
    for (int i = 0; i < 3; i++) rgb[i] = (sea[i] * GLOBE_SEA_K * 0.8f * (1 - melt) + cov[i] * 0.85f * melt) * pulse;
    return 1;
}

static void scene_color(const globe_t *g, globe_mode_t m, const globe_led_info_t *L, float rgb[3]) {
    float t = g->t_ms / 1000.0f;
    if (m == GLOBE_FACE) {
        rgb[0] = rgb[1] = rgb[2] = 0;
        return;
    }
    if (g->accessory == GLOBE_ACC_HELMET && (m == GLOBE_MUSIC || m == GLOBE_COVER) && helmet_music(g, m, L, rgb)) return;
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
        /* 封面浮在颜色的海上慢慢绕着球转；封面边上的颜色往外化开，越远越淡，融进海里 */
        float az = atan2f(L->x, L->z) / DEG, u, v, cov[3];
        sea_color(g, az, L->polar, rgb);
        for (int i = 0; i < 3; i++) rgb[i] *= GLOBE_SEA_K;
        float k = cover_uv(g, az, L->polar, &u, &v);
        cover_texel(g, u, v, cov);                                    /* 封面外面：取最近那条边的颜色 */
        if (k > 0) {
            for (int i = 0; i < 3; i++) rgb[i] = rgb[i] * (1 - k) + cov[i] * k;
        } else {
            float du = fmaxf(fabsf(u - 0.5f) - 0.5f, 0), dv = fmaxf(fabsf(v - 0.5f) - 0.5f, 0);
            float dist = hypotf(du, dv) * 2 * GLOBE_COVER_HALF_DEG, melt = 0.8f * expf(-dist / GLOBE_MELT_DEG * 2.2f);
            for (int i = 0; i < 3; i++) rgb[i] = rgb[i] * (1 - melt) + cov[i] * melt;
        }
        /* 背对人的那半边：灯珠占空比降到 15%（人眼亮度 ≈ 0.15^0.4），电留给正面 */
        float t = clampf((L->front - 60.0f) / 60.0f, 0, 1), back = 1 - 0.85f * t * t * (3 - 2 * t);
        float pk = powf(back, 0.4f);
        for (int i = 0; i < 3; i++) rgb[i] *= pk;
        float pulse = 0.9f + 0.1f * g->beat;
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

/* 一颗灯在头盔的哪里：返回 1 = 窗口里（u, v 是窗口里的位置 0–1），2 = 裙边（下沿下面），0 = 被盖住 */
/* 头盔在这个方位（离正前方 aaz 度）盖到离球顶多少度——和 tools/helmet_models.py 的 theta_max 一样：
 * 正面 ±50° 只盖到窗口上沿，再往外 6° 圆滑地一直降到下沿。所以窗口越往下越宽（下沿那里到 ±56°） */
static float helmet_open_polar(float aaz) {
    float t = clampf((aaz - GLOBE_HELMET_WIN_AZ) / GLOBE_HELMET_RAMP, 0, 1);
    t = t * t * (3 - 2 * t);
    return GLOBE_HELMET_WIN_TOP + (GLOBE_HELMET_EDGE - GLOBE_HELMET_WIN_TOP) * t;
}

/* 这颗灯露不露在头盔外面：按头盔开口的真实形状，再往头盔下面多亮 OVERLAP 度（上、左右都多一圈），不露黑缝。
 * 返回 1 = 正面窗口那一块（u、v = 在窗口里的位置），2 = 别处的裙边，0 = 被盖住 */
static int helmet_where(const globe_led_info_t *L, float *u, float *v) {
    float az = atan2f(L->x, L->z) / DEG, aaz = fabsf(az);
    if (L->polar < helmet_open_polar(fmaxf(aaz - GLOBE_HELMET_OVERLAP, 0)) - GLOBE_HELMET_OVERLAP) return 0;
    if (u) *u = (az + GLOBE_HELMET_WIN_AZ) / (2 * GLOBE_HELMET_WIN_AZ);
    if (v) *v = (L->polar - GLOBE_HELMET_WIN_TOP) / (GLOBE_HELMET_EDGE - GLOBE_HELMET_WIN_TOP);
    return aaz <= GLOBE_HELMET_WIN_AZ + GLOBE_HELMET_RAMP + GLOBE_HELMET_OVERLAP && L->polar < GLOBE_HELMET_EDGE + GLOBE_ACC_MARGIN ? 1 : 2;
}

int globe_helmet_lit(const globe_t *g, int k) {
    (void)g;
    return helmet_where(&GLOBE_LEDS[k], NULL, NULL) != 0;
}

void globe_set_accessory(globe_t *g, globe_accessory_t a) {
    g->accessory = a;
    for (int k = 0; k < GLOBE_TOTAL; k++) {
        const globe_led_info_t *L = &GLOBE_LEDS[k];
        int c = 0;
        if (a == GLOBE_ACC_HELMET) c = helmet_where(L, NULL, NULL) == 0;
        else if (a == GLOBE_ACC_BAND) c = L->polar <= GLOBE_BAND_DEG + GLOBE_ACC_MARGIN && fabsf(L->z) < GLOBE_BAND_HALF_W;
        g->covered[k] = (uint8_t)c;
    }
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
    float clock_w, temp_w, next_w;
    clock_weights(g, &clock_w, &temp_w, &next_w);
    for (int k = 0; k < GLOBE_TOTAL; k++) {
        const globe_led_info_t *L = &GLOBE_LEDS[k];
        float a[3], b[3], c[3];
        scene_color(g, g->mode, L, a);
        if (mix > 0) {
            scene_color(g, g->prev_mode, L, b);
            for (int i = 0; i < 3; i++) a[i] = a[i] * (1 - mix) + b[i] * mix;
        }
        float hole = clampf((L->front - radius) / 8.0f, 0, 1) * duck;
        /* 叠在上面的：日出、待机的天气、进度光带、做饭步骤（人眼亮度，和底层一起做 gamma） */
        float extra[3] = {0, 0, 0}, tmp[3];
        if (g->sunrise > 0) {
            sunrise_light(g->sunrise, L, tmp);
            for (int i = 0; i < 3; i++) extra[i] = fmaxf(extra[i], tmp[i]);
        }
        float clock_px = 0;
        if (g->clock_mix > 0) {
            int col = (int)lroundf(L->gu), row = (int)lroundf(L->gv);
            if (L->front < GLOBE_FACE_HALF_DEG && fabsf(L->gu - col) < 0.3f && g->standby != STANDBY_SKY && g->clock_valid)
                clock_px = clock_w * clock_cell(g, col, row) + temp_w * temp_cell(g, col, row) + next_w * next_cell(g, col, row);
            if (g->standby != STANDBY_MINIMAL) weather_light(g, L, k, tmp);
            else tmp[0] = tmp[1] = tmp[2] = 0;
            /* 字那一块天气淡一点，数字才清楚 */
            float behind = (fabsf(L->gu - 15.5f) < 15 && L->gv > CLOCK_ROW - 2 && L->gv < CLOCK_ROW + 9 && L->front < GLOBE_FACE_HALF_DEG) ? 0.2f : 1;
            float far_dim = g->standby == STANDBY_SKY ? 1.3f : 0.5f + 0.5f * g->near_mix;   /* 远处的样子：天气淡一半，字更显眼；「窗」只有天，亮一点 */
            if (g->standby == STANDBY_SKY) behind = 1;
            for (int i = 0; i < 3; i++) extra[i] += tmp[i] * behind * far_dim * g->clock_mix;
        }
        band_light(g, L, tmp);
        for (int i = 0; i < 3; i++) extra[i] = fmaxf(extra[i], tmp[i]);
        steps_light(g, L, tmp);
        for (int i = 0; i < 3; i++) extra[i] = fmaxf(extra[i], tmp[i]);
        float face[3] = {0, 0, 0}, reveal = 1;
        if (g->booting || g->shutting) {
            static const float EYE[3] = {0x56 / 255.0f, 0xDE / 255.0f, 0xFF / 255.0f};
            float v = g->booting ? boot_light(g, L, &reveal) : shutdown_light(g, L, &reveal);
            for (int i = 0; i < 3; i++) a[i] = fmaxf(a[i], v * EYE[i]);
            hole = 1;
        }
        if (clock_px > 0) {
            /* 字用眼睛的蓝，晚上更暗 */
            static const float EYE_C[3] = {0x56 / 255.0f, 0xDE / 255.0f, 0xFF / 255.0f};
            float far_k = 1.0f + 0.35f * (1 - g->near_mix);           /* 远处的样子：字亮 35% */
            float b = (g->night ? 0.25f : 0.55f) * far_k * clock_px * g->clock_mix;
            for (int i = 0; i < 3; i++) extra[i] = fmaxf(extra[i], EYE_C[i] * b);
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
            float s = clampf(a[i] * hole + extra[i], 0, 1);
            c[i] = s * s * sqrtf(s) /* ≈ s^2.5：人眼亮度 → 灯珠占空比 */ + face[i] * g->eyes * rest_k * (1 - g->clock_mix);
            out[k * 3 + i] = (uint8_t)(clampf(c[i] * scale * g->night_dim, 0, 1) * 255.0f + 0.5f);
        }
        if (g->covered[k]) out[k * 3] = out[k * 3 + 1] = out[k * 3 + 2] = 0;          /* 被发箍 / 头盔盖住的灯不点 */
    }
    /* 功耗上限：超了就整体按比例调暗 */
    int scene = g->mode != GLOBE_FACE || mix > 0 || g->sunrise > 0 || g->clock_mix > 0;
    uint32_t cap = scene ? GLOBE_CAP_SCENE_MW : GLOBE_CAP_FACE_MW;
    if (g->clock_mix > 0 && g->mode == GLOBE_FACE && mix == 0 && g->sunrise <= 0) cap = GLOBE_CAP_STANDBY_MW;   /* 待机一直亮着，要省电 */
    if (g->budget_mw && g->budget_mw < cap) cap = g->budget_mw;      /* 电不够（挂坠在充电、电机在转）时灯让路 */
    uint32_t mw = globe_power_mw(out);
    if (mw > cap) {
        uint32_t k = (uint32_t)((uint64_t)cap * 65536 / mw);
        for (int i = 0; i < GLOBE_TOTAL * 3; i++) out[i] = (uint8_t)((out[i] * k) >> 16);
    }
}
