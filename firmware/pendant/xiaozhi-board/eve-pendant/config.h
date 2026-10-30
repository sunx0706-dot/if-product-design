// 伊芙挂坠主板（hardware/pendant）的引脚，和 build_main.py 的 S3_PINS 一一对应。
#ifndef EVE_PENDANT_CONFIG_H
#define EVE_PENDANT_CONFIG_H

#include <driver/gpio.h>

#define AUDIO_INPUT_SAMPLE_RATE 16000
#define AUDIO_OUTPUT_SAMPLE_RATE 16000     // 麦克风和功放共用一组 I2S 时钟，收发同一个采样率

#define BOOT_BUTTON_GPIO GPIO_NUM_0         // 圆顶按下去（深睡也能叫醒）
#define VBAT_ADC_GPIO GPIO_NUM_1            // 电池电压 ÷ 2（ADC1 通道 0）
#define PWR_DET_GPIO GPIO_NUM_2             // 插着 USB 充电器（÷ 2）
#define AUDIO_I2S_GPIO_BCLK GPIO_NUM_4
#define AUDIO_I2S_GPIO_WS GPIO_NUM_5
#define AUDIO_I2S_GPIO_DOUT GPIO_NUM_6      // → 功放 MAX98357A
#define AUDIO_I2S_GPIO_DIN GPIO_NUM_7       // ← 两颗 ICS-43434（左右声道）
#define AUDIO_AMP_SD_GPIO GPIO_NUM_8        // 功放开关
#define LED_DATA_GPIO GPIO_NUM_9            // 灯板数据（经 74AHCT1G125 升到 5V）
#define LED_EN_GPIO GPIO_NUM_10             // 灯板电源（同时是给耳机供电的那路 5V）
#define I2C_SDA_GPIO GPIO_NUM_11            // 加速度计 LIS3DH 0x18、TUSB320 0x67
#define I2C_SCL_GPIO GPIO_NUM_12
#define IMU_INT_GPIO GPIO_NUM_13            // 加速度计：动了（深睡也能叫醒）
#define VIB_GPIO GPIO_NUM_14                // 振动马达（PWM）
#define CHG_STAT_GPIO GPIO_NUM_15           // USB 充电：低 = 在充
#define QI_CHG_GPIO GPIO_NUM_16             // 无线充：低 = 在充
#define USB_ID_GPIO GPIO_NUM_17             // TUSB320：低 = 插的是耳机（要我们供电）
#define OTG_EN_GPIO GPIO_NUM_18             // 给耳机供电 + 停止 USB 充电

#define LIS3DH_ADDR 0x18
#define VIB_MAX_DUTY 0.7f                   // 马达额定 3V，电池满电 4.2V：占空比最多 70%

#endif
