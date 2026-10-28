# 碗沿板 v0.1 · 原理图（文字版）

电路板由 `build_rim.py` 按下面的连接关系生成，这份文件由 `finish_rim.py` 从电路板里导出，两者一致。

| 元件 | 作用 | 引脚 → 网络 |
| --- | --- | --- |
| C1 | 5V 储能 | 1→+5V，2→GND |
| C2 |  | 1→MIC_VDD，2→GND |
| C3 |  | 1→MIC_VDD，2→GND |
| C4 |  | 1→MIC_VDD，2→GND |
| C5 |  | 1→MIC_VDD，2→GND |
| C6 |  | 1→MIC_VDD，2→GND |
| C10 |  | 1→+5V，2→GND |
| C11 |  | 1→+5V，2→GND |
| C12 |  | 1→+5V，2→GND |
| C13 |  | 1→+5V，2→GND |
| C14 |  | 1→+5V，2→GND |
| C15 |  | 1→+5V，2→GND |
| C16 |  | 1→+5V，2→GND |
| C17 |  | 1→+5V，2→GND |
| C18 |  | 1→+5V，2→GND |
| C19 |  | 1→+5V，2→GND |
| C20 |  | 1→+5V，2→GND |
| C21 |  | 1→+5V，2→GND |
| D1 | 状态灯第 1 颗（共 24 颗，串在一起） | 1→RL1，2→GND，3→RIM_LED，4→+5V |
| D2 |  | 1→RL2，2→GND，3→RL1，4→+5V |
| D3 |  | 1→RL3，2→GND，3→RL2，4→+5V |
| D4 |  | 1→RL4，2→GND，3→RL3，4→+5V |
| D5 |  | 1→RL5，2→GND，3→RL4，4→+5V |
| D6 |  | 1→RL6，2→GND，3→RL5，4→+5V |
| D7 |  | 1→RL7，2→GND，3→RL6，4→+5V |
| D8 |  | 1→RL8，2→GND，3→RL7，4→+5V |
| D9 |  | 1→RL9，2→GND，3→RL8，4→+5V |
| D10 |  | 1→RL10，2→GND，3→RL9，4→+5V |
| D11 |  | 1→RL11，2→GND，3→RL10，4→+5V |
| D12 |  | 1→RL12，2→GND，3→RL11，4→+5V |
| D13 |  | 1→RL13，2→GND，3→RL12，4→+5V |
| D14 |  | 1→RL14，2→GND，3→RL13，4→+5V |
| D15 |  | 1→RL15，2→GND，3→RL14，4→+5V |
| D16 |  | 1→RL16，2→GND，3→RL15，4→+5V |
| D17 |  | 1→RL17，2→GND，3→RL16，4→+5V |
| D18 |  | 1→RL18，2→GND，3→RL17，4→+5V |
| D19 |  | 1→RL19，2→GND，3→RL18，4→+5V |
| D20 |  | 1→RL20，2→GND，3→RL19，4→+5V |
| D21 |  | 1→RL21，2→GND，3→RL20，4→+5V |
| D22 |  | 1→RL22，2→GND，3→RL21，4→+5V |
| D23 |  | 1→RL23，2→GND，3→RL22，4→+5V |
| D24 |  | 2→GND，3→RL23，4→+5V |
| D25 | 静音红灯：电直接来自静音开关 | 1→GND，2→MUTE_LED_K |
| J1 | 排线插座：接底座主板 J10 | 1→+5V，10→GND，2→GND，3→MIC_VDD，4→MUTE_LED，5→I2S_BCLK，6→I2S_WS，7→MIC_D0，8→MIC_D1，9→RIM_LED |
| MK1 | 麦克风 1（左，数据线 0） | 1→M_WS，2→GND，3→GND，4→M_BCLK，5→MIC_VDD，6→MIC_D0 |
| MK2 | 麦克风 2（右，数据线 0） | 1→M_WS，2→MIC_VDD，3→GND，4→M_BCLK，5→MIC_VDD，6→MIC_D0 |
| MK3 | 麦克风 3（左，数据线 1） | 1→M_WS，2→GND，3→GND，4→M_BCLK，5→MIC_VDD，6→MIC_D1 |
| MK4 | 麦克风 4（右，数据线 1） | 1→M_WS，2→MIC_VDD，3→GND，4→M_BCLK，5→MIC_VDD，6→MIC_D1 |
| R1 | 数据线下拉 | 1→MIC_D0，2→GND |
| R2 | 数据线下拉 | 1→MIC_D1，2→GND |
| R3 | 红灯限流 | 1→MUTE_LED，2→MUTE_LED_K |
| U1 | 麦克风时钟缓冲（由 MIC_VDD 供电，静音时一起断电） | 1→I2S_BCLK，2→GND，3→I2S_WS，4→M_WS，5→MIC_VDD，6→M_BCLK |
