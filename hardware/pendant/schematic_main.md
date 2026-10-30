# 挂坠主板 v0.1 · 原理图（文字版）

电路板由脚本按下面的连接关系生成，这份文件从电路板里导出，两者一致。

| 元件 | 作用 | 引脚 → 网络 |
| --- | --- | --- |
| ANT1 | 2.4 GHz 贴片天线 | 1→RF_ANT |
| C1 |  | 1→VDD3P3，2→GND |
| C2 |  | 1→+3V3，2→GND |
| C3 |  | 1→+3V3，2→GND |
| C4 |  | 1→+3V3，2→GND |
| C5 |  | 1→+3V3，2→GND |
| C6 |  | 1→+3V3，2→GND |
| C7 |  | 1→+3V3，2→GND |
| C8 |  | 1→VDD_SPI，2→GND |
| C9 |  | 1→VDD_SPI，2→GND |
| C10 |  | 1→CHIP_PU，2→GND |
| C11 |  | 1→XTAL_P，2→GND |
| C12 |  | 1→XTAL_N，2→GND |
| C13 | 射频匹配（先不贴） | 1→RF_CHIP，2→GND |
| C14 | 射频匹配（先不贴） | 1→RF_ANT，2→GND |
| C15 |  | 1→CHG_IN，2→GND |
| C16 |  | 1→VBAT，2→GND |
| C17 |  | 1→VBAT_ADC，2→GND |
| C18 |  | 1→VBAT，2→GND |
| C19 |  | 1→+3V3，2→GND |
| C20 |  | 1→LED_IN，2→GND |
| C21 |  | 1→+5V_LED，2→GND |
| C22 |  | 1→+5V_LED，2→GND |
| C23 |  | 1→+5V_LED，2→GND |
| C24 |  | 1→+3V3，2→GND |
| C25 |  | 1→+3V3，2→GND |
| C26 |  | 1→VBAT，2→GND |
| C27 |  | 1→VBAT，2→GND |
| C28 |  | 1→+3V3，2→GND |
| C31 | 无线充串联谐振（按线圈调） | 1→QI_COIL1，2→QI_AC1 |
| C32 | 无线充串联谐振（按线圈调） | 1→QI_COIL1，2→QI_AC1 |
| C34 | 无线充并联谐振（按线圈调） | 1→QI_AC1，2→QI_AC2 |
| C35 |  | 1→QI_BOOT1，2→QI_AC1 |
| C36 |  | 1→QI_BOOT2，2→QI_AC2 |
| C37 |  | 1→QI_COMM1，2→QI_AC1 |
| C38 |  | 1→QI_COMM2，2→QI_AC2 |
| C39 |  | 1→QI_CLAMP1，2→QI_AC1 |
| C40 |  | 1→QI_CLAMP2，2→QI_AC2 |
| C41 |  | 1→QI_RECT，2→GND |
| C42 |  | 1→QI_RECT，2→GND |
| C43 |  | 1→VBAT，2→GND |
| C44 |  | 1→+3V3，2→GND |
| D1 | USB → 充电 | 1→CHG_IN，2→VBUS |
| D3 | 升压二极管 | 1→+5V_LED，2→BST_SW |
| D4 | 马达续流二极管 | 1→VBAT，2→LRA_N |
| J1 | USB-C：充电、下载程序 | A1→GND，A12→GND，A4→VBUS，A5→CC1，A6→USB_DP，A7→USB_DM，A9→VBUS，B1→GND，B12→GND，B4→VBUS，B5→CC2，B6→USB_DP，B7→USB_DM，B9→VBUS，S1→GND |
| L1 | 模拟电源滤波 2.0 nH | 1→+3V3，2→VDD3P3 |
| L2 | 晶振串联 24 nH | 1→XTAL_P，2→XTAL_P_CHIP |
| L3 | 升压电感 | 1→LED_IN，2→BST_SW |
| MK1 | 麦克风（左声道） | 1→I2S_WS，2→GND，3→GND，4→I2S_BCLK，5→+3V3，6→MIC_DATA |
| MK2 | 麦克风（右声道） | 1→I2S_WS，2→+3V3，3→GND，4→I2S_BCLK，5→+3V3，6→MIC_DATA |
| P1 | 接灯板：数据 | 1→LED_DIN |
| P2 | 接灯板：地 | 1→GND |
| P3 | 接灯板：5V | 1→+5V_LED |
| P4 | 接灯板：地 | 1→GND |
| P5 | 接灯板：5V | 1→+5V_LED |
| P6 | 接灯板：地 | 1→GND |
| Q1 | 灯板电源开关 | 1→LED_G，2→VBAT，3→LED_IN |
| Q2 | 开关驱动 | 1→LED_EN，2→GND，3→LED_G |
| Q3 | 振动马达开关（PWM 调强弱） | 1→HAP_G，2→GND，3→LRA_N |
| Q4 | 耳机供电开关（和 Q8 背靠背） | 1→VBUS_G，2→VBUS_MID，3→+5V_LED |
| Q5 | 耳机供电开关驱动 | 1→OTG_EN，2→GND，3→VBUS_G |
| Q6 | 充电开关（PROG） | 1→CHG_ON，2→GND，3→PROG_LO |
| Q7 | 插耳机时停充 | 1→OTG_EN，2→GND，3→CHG_ON |
| Q8 | 耳机供电开关（和 Q4 背靠背） | 1→VBUS_G，2→VBUS_MID，3→VBUS |
| R1 |  | 1→+3V3，2→CHIP_PU |
| R2 | 射频匹配（先用 0 Ω） | 1→RF_CHIP，2→RF_ANT |
| R5 |  | 1→PROG，2→PROG_LO |
| R6 |  | 1→+3V3，2→CHG_STAT |
| R7 |  | 1→CHG_IN，2→PWR_DET |
| R8 |  | 1→PWR_DET，2→GND |
| R9 |  | 1→VBAT，2→VBAT_ADC |
| R10 |  | 1→VBAT_ADC，2→GND |
| R11 |  | 1→VBAT，2→LED_G |
| R12 |  | 1→LED_EN，2→GND |
| R13 |  | 1→+5V_LED，2→BST_FB |
| R14 |  | 1→BST_FB，2→GND |
| R15 |  | 1→LED_D5V，2→LED_DIN |
| R16 |  | 1→MIC_DATA，2→GND |
| R17 |  | 1→AMP_SD，2→AMP_SDM |
| R18 |  | 1→+3V3，2→I2C_SDA |
| R19 |  | 1→+3V3，2→I2C_SCL |
| R20 |  | 1→+3V3，2→BTN |
| R21 | 无线充限流 | 1→QI_ILIM，2→QI_FOD |
| R22 | 无线充限流 + 异物检测（按线圈调） | 1→QI_FOD，2→GND |
| R23 |  | 1→QI_TERM，2→GND |
| R24 |  | 1→QI_TS，2→GND |
| R25 |  | 1→+3V3，2→QI_CHG |
| R26 |  | 1→HAP_EN，2→HAP_G |
| R27 |  | 1→HAP_G，2→GND |
| R28 |  | 1→VBUS_MID，2→VBUS_G |
| R29 |  | 1→OTG_EN，2→GND |
| R30 |  | 1→CHG_IN，2→CHG_ON |
| R32 |  | 1→VBUS，2→VBUS_DET |
| R33 |  | 1→+3V3，2→USB_ID |
| SW1 | 按键（圆顶按下去） | 1→BTN，2→GND |
| TP1 | 电池 + | 1→VBAT |
| TP2 | 电池 − | 1→GND |
| TP3 | 喇叭 + | 1→SPK_P |
| TP4 | 喇叭 − | 1→SPK_N |
| TP5 | 振动马达 + | 1→VBAT |
| TP6 | 振动马达 − | 1→LRA_N |
| TP7 | 无线充线圈 1 | 1→QI_COIL1 |
| TP8 | 无线充线圈 2 | 1→QI_AC2 |
| U1 | ESP32-S3R8：主控（芯片内 8 MB PSRAM，Wi-Fi + 蓝牙） | 1→RF_CHIP，10→I2S_WS，11→AMP_DIN，12→MIC_DATA，13→AMP_SD，14→LED_D33，15→LED_EN，16→I2C_SDA，17→I2C_SCL，18→IMU_INT，19→HAP_EN，2→VDD3P3，20→+3V3，21→CHG_STAT，22→QI_CHG，23→USB_ID，24→OTG_EN，25→USB_DM，26→USB_DP，29→VDD_SPI，3→VDD3P3，30→FL_HOLD，31→FL_WP，32→FL_CS，33→FL_CLK，34→FL_DO，35→FL_DI，4→CHIP_PU，46→+3V3，5→BTN，53→XTAL_N，54→XTAL_P_CHIP，55→+3V3，56→+3V3，57→GND，6→VBAT_ADC，7→PWR_DET，9→I2S_BCLK |
| U2 | 16 MB 闪存 | 1→FL_CS，2→FL_DO，3→FL_WP，4→GND，5→FL_DI，6→FL_CLK，7→FL_HOLD，8→VDD_SPI，9→GND |
| U3 | 锂电池充电（充满自动停） | 1→CHG_STAT，2→GND，3→VBAT，4→CHG_IN，5→PROG |
| U4 | 电池 → 3.3V | 1→VBAT，2→GND，3→VBAT，5→+3V3 |
| U5 | 升压 5.1V（给灯板） | 1→BST_SW，2→GND，3→BST_FB，4→LED_IN，5→LED_IN |
| U6 | 灯珠数据 3.3V → 5V | 1→GND，2→LED_D33，3→GND，4→LED_D5V，5→+5V_LED |
| U7 | 功放（推小喇叭） | 1→AMP_DIN，10→SPK_N，11→GND，14→I2S_WS，15→GND，16→I2S_BCLK，17→GND，3→GND，4→AMP_SDM，7→VBAT，8→VBAT，9→SPK_P |
| U8 | 三轴加速度计（拿起来亮屏） | 1→+3V3，10→GND，11→IMU_INT，12→GND，14→+3V3，4→I2C_SCL，5→GND，6→I2C_SDA，7→GND，8→+3V3 |
| U9 | USB 静电保护 | 1→USB_DM，2→GND，3→USB_DP，4→USB_DP，5→VBUS，6→USB_DM |
| U11 | BQ51050B：无线充接收 + 电池充电（充满自动停） | 1→GND，10→QI_TERM，11→GND，12→QI_ILIM，13→QI_TS，14→QI_FOD，15→QI_COMM2，16→QI_CLAMP2，17→QI_BOOT2，18→QI_RECT，19→QI_AC2，2→QI_AC1，20→GND，21→GND，3→QI_BOOT1，4→VBAT，5→QI_CLAMP1，6→QI_COMM1，7→QI_CHG，9→GND |
| U12 | TUSB320：USB-C 两用（充电 / 给耳机供电） | 1→CC1，10→GND，11→GND，12→+3V3，2→CC2，4→VBUS_DET，5→+3V3，7→I2C_SDA，8→I2C_SCL，9→USB_ID |
| Y1 | 40 MHz 晶振 | 1→XTAL_P，2→GND，3→XTAL_N，4→GND |
