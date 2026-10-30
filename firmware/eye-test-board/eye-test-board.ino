/*
 * 伊芙灯珠测试板 v1 的固件：在 400 颗灯珠上显示伊芙的眼睛。
 *
 * - 上电后自动轮播表情（平时、眨眼、开心、好奇……），和网页版眼睛播放器一样
 * - 按一下 BOOT 键：切到下一个表情并停住；再长按 1 秒：恢复自动轮播
 * - 用 USB 串口（115200）输入表情名（如 happy、love），回车就显示；输入 b0–b255 调整亮度
 *
 * 表情引擎和表情数据来自 firmware/face/（由 sync.sh 复制进来，不要在这里改）。
 */
#include <Arduino.h>
#include "esp32-hal-rmt.h"
#include "face_engine.h"

#define LED_PIN 4        // ESP32-S3 的 IO4 → 电平转换 → 第一颗灯珠
#define BOOT_PIN 0
#define COLS 25
#define ROWS 16
#define NUM_LEDS (COLS * ROWS)
#define GRID_COL0 3      // 板子第 0 列对应表情网格的第 3 列
#define GRID_ROW0 3
// 灯珠电流估算：每个颜色通道满亮约 5 mA。USB 一般给 1.5 A 以上，这里按 1.2 A 封顶
#define MAX_MA 1200
#define MA_PER_CHANNEL 5

static face_engine_t eng;
static uint8_t grid[FACE_GRID * FACE_GRID * 3];
static uint8_t leds[NUM_LEDS * 3];
static rmt_data_t symbols[NUM_LEDS * 24];
static int chain_of[ROWS][COLS];   // 板子上 (行, 列) → 串联第几颗

static const struct { const char *name; uint16_t ms; } SHOW[] = {
  {"calm", 2600}, {"blink", 140}, {"calm", 1800}, {"look_left", 1400}, {"calm", 900}, {"happy", 2200},
  {"calm", 1500}, {"curious", 1800}, {"puzzled", 1800}, {"joy", 2000}, {"calm", 1600}, {"wink", 1200},
  {"thinking", 2000}, {"exclaim", 1200}, {"starry", 1800}, {"calm", 1500}, {"love", 1800}, {"shy", 1800},
  {"cute", 1800}, {"thanks", 1800}, {"music", 2000}, {"yummy", 1600}, {"excited", 1600}, {"calm", 1200},
  {"yawn", 1600}, {"sleeping", 2600}, {"calm", 1500}, {"confirm", 2000}, {"calm", 1500},
};
static const int SHOW_N = sizeof(SHOW) / sizeof(SHOW[0]);

static void build_chain_map() {
  // 和电路板一致：从右下角开始，最下一行从右往左，上一行从左往右，蛇形往上
  int idx = 0;
  for (int k = 0; k < ROWS; k++) {
    int row = ROWS - 1 - k;
    for (int n = 0; n < COLS; n++) {
      int col = (k % 2 == 0) ? COLS - 1 - n : n;
      chain_of[row][col] = idx++;
    }
  }
}

static void show_leds() {
  // WS2812 的位时序（RMT 时钟 10 MHz，一格 0.1 µs）：0 = 高 0.3 µs + 低 0.9 µs；1 = 高 0.7 µs + 低 0.6 µs
  int s = 0;
  for (int i = 0; i < NUM_LEDS; i++) {
    uint8_t grb[3] = {leds[i * 3 + 1], leds[i * 3], leds[i * 3 + 2]};
    for (int c = 0; c < 3; c++)
      for (int b = 7; b >= 0; b--) {
        bool one = grb[c] & (1 << b);
        symbols[s].level0 = 1; symbols[s].duration0 = one ? 7 : 3;
        symbols[s].level1 = 0; symbols[s].duration1 = one ? 6 : 9;
        s++;
      }
  }
  rmtWrite(LED_PIN, symbols, s, RMT_WAIT_FOR_EVER);
  delayMicroseconds(300);   // 复位信号
}

static void render() {
  face_render(&eng, grid);
  for (int r = 0; r < ROWS; r++)
    for (int c = 0; c < COLS; c++) {
      const uint8_t *g = &grid[((r + GRID_ROW0) * FACE_GRID + (c + GRID_COL0)) * 3];
      uint8_t *o = &leds[chain_of[r][c] * 3];
      o[0] = g[0]; o[1] = g[1]; o[2] = g[2];
    }
  show_leds();
}

static int step = 0;
static uint32_t step_until = 0;
static bool autoplay = true;

static void set_face(const char *name) {
  int id = face_find(name);
  if (id < 0) { Serial.printf("没有这个表情：%s\n", name); return; }
  face_set(&eng, id);
  Serial.printf("表情：%s\n", name);
}

void setup() {
  Serial.begin(115200);
  pinMode(BOOT_PIN, INPUT_PULLUP);
  build_chain_map();
  rmtInit(LED_PIN, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000);
  face_init(&eng, esp_random());
  eng.brightness = 160;
  eng.power_cap = (uint32_t)MAX_MA * 255 / MA_PER_CHANNEL;
  Serial.println("伊芙灯珠测试板 v1：输入表情名（如 happy），或 b0–b255 调亮度");
}

void loop() {
  static uint32_t last = millis();
  uint32_t now = millis();
  face_tick(&eng, now - last);
  last = now;

  if (autoplay && (int32_t)(now - step_until) >= 0) {
    set_face(SHOW[step].name);
    step_until = now + SHOW[step].ms;
    step = (step + 1) % SHOW_N;
  }

  // BOOT 键：短按换下一个表情并停住，长按恢复轮播
  static uint32_t pressed_at = 0;
  bool down = digitalRead(BOOT_PIN) == LOW;
  if (down && !pressed_at) pressed_at = now;
  if (!down && pressed_at) {
    if (now - pressed_at > 1000) { autoplay = true; Serial.println("自动轮播"); }
    else { autoplay = false; set_face(SHOW[step].name); step = (step + 1) % SHOW_N; }
    pressed_at = 0;
  }

  // 串口命令
  static char buf[32];
  static int len = 0;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (len) {
        buf[len] = 0;
        if (buf[0] == 'b' && isdigit((unsigned char)buf[1])) {
          eng.brightness = constrain(atoi(buf + 1), 0, 255);
          Serial.printf("亮度：%d\n", eng.brightness);
        } else {
          autoplay = false;
          set_face(buf);
        }
      }
      len = 0;
    } else if (len < (int)sizeof(buf) - 1) {
      buf[len++] = ch;
    }
  }

  render();     // 400 颗灯珠刷一次约 12 ms，约 60 帧
}
