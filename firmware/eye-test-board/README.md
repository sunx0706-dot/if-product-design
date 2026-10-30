# 灯珠测试板固件

让「伊芙灯珠测试板 v1」显示伊芙的眼睛：自动轮播表情、按 BOOT 键切换、USB 串口里输入表情名切换。

## 刷进板子（不用装任何软件，用 Chrome 或 Edge 浏览器）

1. 按住板子上的 **BOOT** 键，同时用 USB-C 线插到电脑，然后松开 BOOT。
2. 用 Chrome 打开乐鑫官方网页刷写工具：https://espressif.github.io/esptool-js/
3. 波特率选 921600，点 **Connect**，在弹出的列表里选新出现的那个 USB 设备。
4. 在下面的 Flash Address 填 `0x0`，文件选最新的固件，点 **Program**，等进度条走完。
   最新固件：GitHub 仓库的 Actions →「固件编译」最近一次 → 下载 `firmware-eye-test-board`，解压得到 `eye-test-board.bin`（每次改了表情都会自动重新编）。
   `release/eye-test-board-v1.bin` 是第一版，只有前 50 个表情的旧样子。
5. 按一下板子上的 **RESET** 键，眼睛就亮了。

## 用法

- 上电自动轮播：平静、眨眼、开心、好奇、眨一只眼、思考、星星眼、爱心眼、卖萌、谢谢、陶醉、好吃、期待、打哈欠、睡着……
- 短按 **BOOT**：换下一个表情并停住；长按 1 秒：恢复轮播。
- 想指定表情：用串口工具（或 Arduino IDE 的串口监视器，115200）输入表情名回车，如 `love`、`cool`；输入 `b80` 把亮度调到 80（0–255）。

## 自己改程序

- `eye-test-board.ino` 是主程序；表情引擎和表情数据在 `../face/`，改完运行 `./sync.sh` 复制进来。
- 用 Arduino IDE 2 打开本文件夹，开发板选 ESP32S3 Dev Module，USB CDC On Boot = Enabled，PSRAM = OPI PSRAM，Flash Size = 16MB。

## 注意

- 程序把灯珠总电流限制在约 1.2 A，USB 口一般都能带动。
- 这个固件已在电脑上编译通过，但还没在真实板子上跑过；板子到手后如果颜色不对、闪烁或不亮，告诉我现象，我来调。
