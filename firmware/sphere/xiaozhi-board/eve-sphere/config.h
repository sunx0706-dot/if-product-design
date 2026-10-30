// IF 球内主板（hardware/sphere-board）的引脚。和板子 README 里的「P4 引脚分配」一一对应。
#ifndef _BOARD_CONFIG_H_
#define _BOARD_CONFIG_H_

#include <driver/gpio.h>

// 声音：经滑环。麦克风（碗沿板）和喇叭功放（底座 MAX98357A）共用一对时钟，P4 是主机
#define AUDIO_SAMPLE_RATE 24000             // 麦克风和喇叭共用一对时钟，采样率一样
#define AUDIO_I2S_GPIO_BCLK GPIO_NUM_9
#define AUDIO_I2S_GPIO_WS GPIO_NUM_10
#define AUDIO_I2S_GPIO_DIN GPIO_NUM_11      // 麦克风数据 0（45° 左声道、315° 右声道），I2S0 收
#define AUDIO_I2S_GPIO_DIN2 GPIO_NUM_12     // 麦克风数据 1（225° 左声道、135° 右声道），I2S1 从机收
#define AUDIO_I2S_GPIO_DOUT GPIO_NUM_13     // 喇叭数据

// 底座串口（经滑环），协议见 firmware/link
#define BASE_UART_NUM UART_NUM_1
#define BASE_UART_TX GPIO_NUM_4
#define BASE_UART_RX GPIO_NUM_5
#define BASE_SYNC_GPIO GPIO_NUM_2

// 6 路灯珠数据（经 74HCT245 变 5V）：第 0 片 A、B，第 1 片 A、B，第 2 片 A、B
#define LED_GPIO_0 GPIO_NUM_20
#define LED_GPIO_1 GPIO_NUM_21
#define LED_GPIO_2 GPIO_NUM_22
#define LED_GPIO_3 GPIO_NUM_23
#define LED_GPIO_4 GPIO_NUM_26
#define LED_GPIO_5 GPIO_NUM_27
// 灯珠电源开关：高 = 通电
#define LED_PWR_FRONT_GPIO GPIO_NUM_28     // 前面两片（脸在这两片上）
#define LED_PWR_BACK_GPIO GPIO_NUM_29      // 后面一片

// 摄像头：MIPI CSI 用专用引脚；I2C 和电源使能
#define CAMERA_I2C_PORT I2C_NUM_0
#define CAMERA_I2C_SCL GPIO_NUM_30
#define CAMERA_I2C_SDA GPIO_NUM_31
#define CAMERA_EN_GPIO GPIO_NUM_32
#define CAMERA_RESET_PIN GPIO_NUM_NC
#define CAMERA_PWDN_PIN GPIO_NUM_NC
#define CAMERA_HFOV_DEG 62.0f               // 镜头水平视角（OV5647 标准镜头约 54–62°；换广角镜头要改，装好后对着人实测校准）
#define CAMERA_MIRROR 0                     // 画面左右颠倒（人在右边、算出来在左边）时改成 1

#define BOOT_BUTTON_GPIO GPIO_NUM_35

#endif  // _BOARD_CONFIG_H_
