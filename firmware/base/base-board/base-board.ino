/*
 * IF 底座主板 v0.1 的固件（ESP32-S3）。
 *
 * 决策都在 base_logic.c（电脑上测过），这里只负责和硬件打交道：
 *   - 滑环串口：收球里 ESP32-P4 的指令，发状态
 *   - 云台电机：STSPIN233 三相驱动 + 磁编码器（默认 GM2804 电机自带的 AS5048A；也支持 MT6701），用 SimpleFOC 做位置控制
 *   - 碗沿 24 颗状态灯（RMT 输出 WS2812 时序）
 *   - 指纹模块（R502 类，Adafruit_Fingerprint 库）
 *   - 功放开关、挂坠无线充开关、静音开关读数
 *
 * USB 串口（115200）调试命令：
 *   zero   把球现在朝的方向记为「正前方」（存进闪存，掉电不丢）
 *   ang    打印编码器角度
 *
 * 需要的库：Simple FOC 2.4、SimpleFOCDrivers 1.0.9、Adafruit Fingerprint 2.1。
 * link.c / base_logic.c 由 sync.sh 从上一级目录复制进来，不要在这里改。
 */
#include <Arduino.h>
#include <Preferences.h>
#include <SPI.h>
#include <SimpleFOC.h>
#include <SimpleFOCDrivers.h>
// 编码器：1 = AS5048A（iFlight GM2804 带编码器款自带，SPI）；0 = MT6701 小板（SSI）
#ifndef ENCODER_AS5048A
#define ENCODER_AS5048A 1
#endif
#if !ENCODER_AS5048A
#include <encoders/mt6701/MagneticSensorMT6701SSI.h>
#endif
#include <Adafruit_Fingerprint.h>
#include "esp32-hal-rmt.h"
#include "base_logic.h"

// ---- 引脚：和 hardware/base-board/build_base.py 一致 ----
#define PIN_LED 4          // 碗沿灯数据（经 74AHCT1G125 升到 5V）
#define PIN_MUTE 5         // MIC_VDD 经 10k 读回来：高 = 麦克风有电（没静音）
#define PIN_AMP 6          // 功放 SD_MODE：高 = 开
#define PIN_QI_EN 7        // 挂坠无线充电源：高 = 开
#define PIN_QI_STAT 15
#define PIN_MOT_U 16
#define PIN_MOT_V 17
#define PIN_MOT_W 18
#define PIN_MOT_EN 8       // 三路半桥使能
#define PIN_MOT_STBY 2     // 低 = 驱动芯片待机
#define PIN_MOT_FAULT 1    // 开漏，低 = 驱动芯片报故障
#define PIN_ENC_CS 9
#define PIN_ENC_CLK 10
#define PIN_ENC_DO 11
#define PIN_FP_TX 12       // ESP32 → 指纹模块
#define PIN_FP_RX 13
#define PIN_FP_IRQ 14      // 手指放上去时变高
#define PIN_P4_TX 21       // 底座 → 球
#define PIN_P4_RX 47

#define POLE_PAIRS 7       // 2804 类云台电机
#define SUPPLY_V 5.0f
#define MOTOR_V_LIMIT 2.5f // 云台电机线圈电阻约 10 Ω，限压 2.5 V（约 0.25 A）

static base_t B;
static HardwareSerial P4(1);
static HardwareSerial FPS(2);
static Adafruit_Fingerprint finger(&FPS);
static SPIClass encSpi(FSPI);
#if ENCODER_AS5048A
// 板上 J7 只有 CS、CLK、DO 三根信号线：AS5048A 的 MOSI 在线上直接接 3V3，
// 它收到的命令就一直是 0xFFFF = 读角度，正好是 SimpleFOC 每次发的那条
static MagneticSensorSPI encoder(AS5048_SPI, PIN_ENC_CS);
#else
static MagneticSensorMT6701SSI encoder(PIN_ENC_CS);
#endif
static BLDCMotor motor(POLE_PAIRS);
static BLDCDriver3PWM driver(PIN_MOT_U, PIN_MOT_V, PIN_MOT_W, PIN_MOT_EN);
static Preferences prefs;
static float front_rad = 0;          // 编码器读数里「正前方」对应的角度
static bool motor_ok = false;
static rmt_data_t rim_symbols[RIM_LEDS * 24];

// ---------------- 碗沿灯 ----------------
static void rim_show(const uint8_t px[RIM_LEDS][3]) {
  // WS2812 时序（RMT 10 MHz）：0 = 高 0.3 µs + 低 0.9 µs；1 = 高 0.7 µs + 低 0.6 µs；颜色顺序 G R B
  int s = 0;
  for (int i = 0; i < RIM_LEDS; i++) {
    uint8_t grb[3] = {px[i][1], px[i][0], px[i][2]};
    for (int c = 0; c < 3; c++)
      for (int b = 7; b >= 0; b--) {
        bool one = grb[c] & (1 << b);
        rim_symbols[s].level0 = 1; rim_symbols[s].duration0 = one ? 7 : 3;
        rim_symbols[s].level1 = 0; rim_symbols[s].duration1 = one ? 6 : 9;
        s++;
      }
  }
  rmtWrite(PIN_LED, rim_symbols, s, RMT_WAIT_FOR_EVER);
}

// ---------------- 指纹：一步一步做，不卡住主循环（电机要一直转） ----------------
enum { FPS_IDLE, FPS_VERIFY, FPS_ENROLL1, FPS_ENROLL_LIFT, FPS_ENROLL2 };
static int fp_state = FPS_IDLE;
static uint32_t fp_deadline = 0;
static uint8_t fp_slot = 0;
static bool fp_ok = false;

static void fp_finish(uint8_t result, uint8_t id, uint16_t score) {
  fp_state = FPS_IDLE;
  base_fp_done(&B, result, id, score);
}

static void fp_step(uint32_t now) {
  if (B.out.fp_cmd != FP_CMD_NONE && fp_state == FPS_IDLE) {
    if (!fp_ok) { fp_finish(FP_SENSOR_ERROR, 0, 0); return; }
    fp_slot = B.out.fp_arg;
    if (B.out.fp_cmd == FP_CMD_DELETE) {
      uint8_t r = fp_slot == 0xFF ? finger.emptyDatabase() : finger.deleteModel(fp_slot);
      fp_finish(r == FINGERPRINT_OK ? FP_DELETED : FP_SENSOR_ERROR, fp_slot, 0);
      return;
    }
    fp_state = B.out.fp_cmd == FP_CMD_VERIFY ? FPS_VERIFY : FPS_ENROLL1;
    fp_deadline = now + 1000UL * (B.out.fp_cmd == FP_CMD_VERIFY ? (fp_slot ? fp_slot : 10) : 20);
  }
  if (fp_state == FPS_IDLE) return;
  if ((int32_t)(now - fp_deadline) > 0) { fp_finish(fp_state == FPS_VERIFY ? FP_TIMEOUT : FP_ENROLL_FAIL, fp_slot, 0); return; }

  uint8_t r = finger.getImage();
  if (fp_state == FPS_ENROLL_LIFT) {            // 录入：第一次按完，等手指抬起来
    if (r == FINGERPRINT_NOFINGER) fp_state = FPS_ENROLL2;
    return;
  }
  if (r == FINGERPRINT_NOFINGER) return;
  if (r != FINGERPRINT_OK) return;              // 图像不好：下一轮再取
  if (fp_state == FPS_VERIFY) {
    if (finger.image2Tz() != FINGERPRINT_OK) return;
    if (finger.fingerFastSearch() == FINGERPRINT_OK) fp_finish(FP_MATCH, finger.fingerID, finger.confidence);
    else fp_finish(FP_NO_MATCH, 0, 0);
  } else if (fp_state == FPS_ENROLL1) {
    if (finger.image2Tz(1) == FINGERPRINT_OK) fp_state = FPS_ENROLL_LIFT;
  } else if (fp_state == FPS_ENROLL2) {
    if (finger.image2Tz(2) != FINGERPRINT_OK) return;
    bool ok = finger.createModel() == FINGERPRINT_OK && finger.storeModel(fp_slot) == FINGERPRINT_OK;
    fp_finish(ok ? FP_ENROLLED : FP_ENROLL_FAIL, fp_slot, 0);
  }
}

// ---------------- 角度换算 ----------------
static float shaft_deg() {             // 相对「正前方」的连续角度（度）
  return (motor.shaft_angle - front_rad) * 180.0f / PI;
}

static void usb_commands() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n' && c != '\r') { line += c; continue; }
    line.trim();
    if (line == "zero") {
      front_rad = motor.shaft_angle;
      prefs.putFloat("front", front_rad);
      Serial.println("ok: 现在的方向记为正前方");
    } else if (line == "ang") {
      Serial.printf("角度 %.1f°\n", shaft_deg());
    }
    line = "";
  }
}

void setup() {
  Serial.begin(115200);
  P4.begin(LINK_BAUD, SERIAL_8N1, PIN_P4_RX, PIN_P4_TX);
  FPS.begin(57600, SERIAL_8N1, PIN_FP_RX, PIN_FP_TX);

  pinMode(PIN_MUTE, INPUT);
  pinMode(PIN_AMP, OUTPUT);
  pinMode(PIN_QI_EN, OUTPUT);
  pinMode(PIN_QI_STAT, INPUT);
  pinMode(PIN_MOT_STBY, OUTPUT);
  pinMode(PIN_MOT_FAULT, INPUT_PULLUP);
  pinMode(PIN_FP_IRQ, INPUT);
  digitalWrite(PIN_AMP, LOW);
  digitalWrite(PIN_QI_EN, LOW);
  digitalWrite(PIN_MOT_STBY, LOW);
  rmtInit(PIN_LED, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 10000000);

  prefs.begin("eve-base");
  front_rad = prefs.getFloat("front", 0);

  // 电机：先校准（会轻轻转一下找方向），失败就报故障，其他功能照常
  encSpi.begin(PIN_ENC_CLK, PIN_ENC_DO, -1, PIN_ENC_CS);
  encoder.init(&encSpi);
  motor.linkSensor(&encoder);
  driver.voltage_power_supply = SUPPLY_V;
  driver.init();
  motor.linkDriver(&driver);
  motor.voltage_limit = MOTOR_V_LIMIT;
  motor.velocity_limit = 6.0f;        // rad/s，比规划的最高速度（180°/s ≈ 3.1 rad/s）留余量
  motor.controller = MotionControlType::angle;
  motor.P_angle.P = 12;
  motor.PID_velocity.P = 0.2f;
  motor.PID_velocity.I = 2;
  motor.LPF_velocity.Tf = 0.02f;
  digitalWrite(PIN_MOT_STBY, HIGH);
  motor.init();
  motor_ok = motor.initFOC() == 1;
  if (!motor_ok) base_motor_fault(&B);
  motor.sensor->update();

  base_init(&B, shaft_deg());
  if (!motor_ok) base_motor_fault(&B);

  finger.begin(57600);
  fp_ok = finger.verifyPassword();
  Serial.printf("底座启动：电机%s，指纹模块%s\n", motor_ok ? "正常" : "校准失败", fp_ok ? "正常" : "没找到");
}

void loop() {
  static uint32_t last_tick = 0, fault_since = 0;
  static bool irq_last = false;

  if (motor_ok) {
    motor.loopFOC();
    motor.move(front_rad + B.out.motor_target_deg * PI / 180.0f);
  }
  while (P4.available()) base_rx_byte(&B, P4.read());

  uint32_t now = millis();
  if (now - last_tick < 10) return;
  last_tick = now;

  // 电机驱动报故障持续 50 ms：停掉
  if (!digitalRead(PIN_MOT_FAULT)) {
    if (!fault_since) fault_since = now;
    else if (now - fault_since > 50 && motor_ok) { motor_ok = false; base_motor_fault(&B); }
  } else {
    fault_since = 0;
  }

  bool muted = !digitalRead(PIN_MUTE);           // 麦克风没电 = 静音
  // 挂坠是否在槽里由无线充模块自己检测（没有挂坠时它不发功率），这里按「在」交给调度
  base_tick(&B, now, shaft_deg(), muted, 1);

  bool irq = digitalRead(PIN_FP_IRQ);
  if (irq && !irq_last && fp_state == FPS_IDLE) base_fp_touch(&B);
  irq_last = irq;
  fp_step(now);

  if (motor_ok) {
    digitalWrite(PIN_MOT_STBY, B.out.motor_on ? HIGH : LOW);
    if (B.out.motor_on) motor.enable(); else motor.disable();
  }
  digitalWrite(PIN_AMP, B.out.amp_on ? HIGH : LOW);
  digitalWrite(PIN_QI_EN, B.out.qi_on ? HIGH : LOW);
  rim_show(B.out.rim);

  uint8_t frame[LINK_MAX_FRAME];
  int n;
  while ((n = base_pop_tx(&B, frame)) > 0) P4.write(frame, n);
  usb_commands();
}
