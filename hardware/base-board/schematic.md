# 底座主板 v0.1 · 原理图（文字版）

电路板由 `build_base.py` 按下面的连接关系生成，这份文件由 `finish_base.py` 从电路板里导出，两者一致。

| 元件 | 作用 | 引脚 → 网络 |
| --- | --- | --- |
| C1 |  | 1→+12V，2→GND |
| C2 |  | 1→+12V，2→GND |
| C3 |  | 1→+12V，2→GND |
| C4 |  | 1→BST，2→SW |
| C5 |  | 1→+5V，2→GND |
| C6 |  | 1→+5V，2→GND |
| C7 |  | 1→+5V，2→GND |
| C8 |  | 1→+5V，2→GND |
| C9 |  | 1→+3V3，2→GND |
| C10 |  | 1→+3V3，2→GND |
| C11 |  | 1→+3V3，2→GND |
| C12 |  | 1→EN，2→GND |
| C13 |  | 1→MIC_VDD，2→GND |
| C14 |  | 1→+5V，2→GND |
| C15 |  | 1→+5V，2→GND |
| C16 |  | 1→+5V，2→GND |
| C17 |  | 1→+5V，2→GND |
| C18 |  | 1→+5V，2→GND |
| C19 |  | 1→QI_5V，2→GND |
| C20 |  | 1→MIC_VDD，2→GND |
| D1 | TVS：插反 / 过压保护 | 1→+12V，2→GND |
| D2 | USB 供电二极管（防倒灌） | 1→+5V，2→VBUS |
| F1 | 自恢复保险丝 | 1→VIN_RAW，2→+12V |
| J1 | 12V 电源插座 | 1→VIN_RAW，2→GND，3→GND |
| J2 | USB-C：只用来给底座的 ESP32 下载程序 | A1→GND，A12→GND，A4→VBUS，A5→CC1，A6→USB_DP，A7→USB_DM，A9→VBUS，B1→GND，B12→GND，B4→VBUS，B5→CC2，B6→USB_DP，B7→USB_DM，B9→VBUS，S1→GND |
| J5 | 喇叭 | 1→SPK_P，2→SPK_N |
| J6 | 电机三相线 | 1→PH_U，2→PH_V，3→PH_W |
| J7 | 磁编码器（测转角） | 1→+3V3，2→GND，3→ENC_CS，4→ENC_CLK，5→ENC_DO |
| J8 | 指纹模块（R502 类） | 1→+3V3，2→GND，3→FP_RXD，4→FP_TXD，5→FP_IRQ，6→+3V3 |
| J9 | 挂坠无线充发射模块 | 1→QI_5V，2→GND，3→QI_ST_RAW |
| J10 | 碗沿板：4 颗麦克风 + 状态灯 + 静音红灯 | 1→+5V，10→GND，2→GND，3→MIC_VDD，4→MUTE_LED，5→M_BCLK，6→M_WS，7→MIC_D0，8→MIC_D1，9→RIM_LED |
| J11 | 滑环：5V / 地（去球里） | 1→+5V，2→+5V，3→GND，4→GND |
| J12 | 滑环：声音、串口（去球里） | 1→I2S_BCLK，2→I2S_WS，3→MIC_D0，4→MIC_D1，5→SPK_DATA，6→P4_TX，7→P4_RX，8→P4_SYNC |
| L1 | 降压电感 | 1→SW，2→+5V |
| Q1 | 挂坠无线充电源开关 | 1→QI_G，2→+5V，3→QI_5V |
| Q2 | Q1 的驱动管 | 1→QI_EN，2→GND，3→QI_G |
| R1 |  | 1→+5V，2→FB5 |
| R2 |  | 1→FB5，2→GND |
| R3 |  | 1→+12V，2→EN5 |
| R4 |  | 1→EN5，2→GND |
| R5 |  | 1→CC1，2→GND |
| R6 |  | 1→CC2，2→GND |
| R7 |  | 1→+3V3，2→EN |
| R8 |  | 1→+3V3，2→IO0 |
| R9 |  | 1→MIC_VDD，2→MUTE_SENSE |
| R10 |  | 1→MUTE_SENSE，2→GND |
| R11 |  | 1→AMP_SD，2→AMP_SDM |
| R12 |  | 1→+3V3，2→MOT_FAULT |
| R13 |  | 1→MOT_STBY，2→GND |
| R14 |  | 1→LED_Y，2→RIM_LED |
| R15 |  | 1→FP_IRQ，2→GND |
| R16 |  | 1→QI_G，2→+5V |
| R17 |  | 1→QI_EN，2→GND |
| R18 |  | 1→QI_ST_RAW，2→QI_STAT |
| R19 |  | 1→QI_STAT，2→GND |
| SW1 | 硬件静音开关：直接断开麦克风电源，同时点亮红灯 | 1→MIC_VDD，2→+3V3，3→MUTE_LED |
| SW2 | RESET | 1→EN，2→GND |
| SW3 | BOOT | 1→IO0，2→GND |
| U1 | 12V → 5V 降压（最大 5A） | 1→GND，2→SW，3→+12V，4→FB5，5→EN5，6→BST |
| U2 | 5V → 3.3V | 1→GND，2→+3V3，3→+5V |
| U3 | ESP32-S3：底座辅助主控 | 1→GND，10→MOT_V，11→MOT_W，12→MOT_EN，13→USB_DM，14→USB_DP，17→ENC_CS，18→ENC_CLK，19→ENC_DO，2→+3V3，20→FP_TXD，21→FP_RXD，22→FP_IRQ，23→P4_TX，24→P4_RX，25→P4_SYNC，27→IO0，3→EN，38→MOT_STBY，39→MOT_FAULT，4→LED_DATA，40→GND，41→GND，5→MUTE_SENSE，6→AMP_SD，7→QI_EN，8→QI_STAT，9→MOT_U |
| U4 | 碗沿灯数据 3.3V → 5V | 1→GND，2→LED_DATA，3→GND，4→LED_Y，5→+5V |
| U5 | I2S 功放 3W | 1→SPK_DATA，10→SPK_N，11→GND，14→I2S_WS，15→GND，16→I2S_BCLK，17→GND，3→GND，4→AMP_SDM，7→+5V，8→+5V，9→SPK_P |
| U6 | 云台电机三相驱动 | 1→MOT_U，10→PH_W，11→MOT_W，12→MOT_EN，13→MOT_FAULT，14→MOT_STBY，15→MOT_V，16→MOT_EN，17→GND，2→MOT_EN，3→PH_U，4→GND，5→+5V，6→GND，7→PH_V，8→GND，9→GND |
| U7 | 麦克风时钟缓冲：由 MIC_VDD 供电，静音时一起断电 | 1→I2S_BCLK，2→GND，3→I2S_WS，4→M_WS，5→MIC_VDD，6→M_BCLK |
