"""伊芙底座主板（Base Board v0.1）：用脚本生成 KiCad 电路板。

圆形 Ø86 mm，放在底座底脚的腔体里，电机支架架在板子上方。4 层板：
  F.Cu 元件和信号线    In1.Cu 整层地    In2.Cu 整层 5V    B.Cu 地 + 少量信号
板上有：12V 电源输入 → 5V/5A 降压 → 3.3V；ESP32-S3（底座辅助主控）；3 W 喇叭功放；云台电机驱动；
硬件静音开关；以及去球里（滑环）、碗沿板、指纹、编码器、挂坠无线充、喇叭、电机的接口。

用法（需要 KiCad 7 自带的 python3）：
  python3 build_base.py            # 生成 base_board.kicad_pcb 和 base_board.dsn
  （用 freerouting 布 base_board.dsn，得到 base_board.ses）
  python3 finish_base.py base_board.ses
"""
import importlib.util
import math
import pathlib

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('eye', HERE.parent / 'eye-test-board' / 'build_board.py')
eye = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eye)
Builder, keepout, V, MM = eye.Builder, eye.keepout, eye.V, eye.MM

R = 43.0                     # 板子半径
# 底座里的方向：y 正方向 = 背面（电源、USB、静音开关从背面露出来），y 负方向 = 正面（指纹、挂坠槽）
ANTENNA = [(-43.0, -10.0), (-34.6, -10.0), (-34.6, 10.0), (-43.0, 10.0)]   # 天线下方所有层不能有铜

R0402, C0402, C0805 = ('Resistor_SMD', 'R_0402_1005Metric'), ('Capacitor_SMD', 'C_0402_1005Metric'), ('Capacitor_SMD', 'C_0805_2012Metric')
JST = 'Connector_JST'


def circle_pts(r, steps=180):
    return [(r * math.cos(2 * math.pi * i / steps), r * math.sin(2 * math.pi * i / steps)) for i in range(steps)]


def edge(B):
    pts = circle_pts(R, 360)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(B.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(x0, y0))
        s.SetEnd(V(x1, y1))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        B.b.Add(s)


def res(B, ref, val, x, y, rot, a, b, lcsc=''):
    B.place(*R0402, ref, val, x, y, rot, {'1': a, '2': b}, lcsc, f'0402 {val}Ω 1%')


def cap(B, ref, val, x, y, rot, a, b='GND'):
    small = val in ('100nF', '1uF')
    lcsc = {'100nF': 'C1525', '1uF': 'C52923', '10uF': 'C15850', '22uF': 'C45783'}[val]
    B.place(*(C0402 if small else C0805), ref, val, x, y, rot, {'1': a, '2': b}, lcsc,
            f'{"0402" if small else "0805"} {val.replace("u", "µ")} {"16V" if small else "25V"}')


def power(B):
    """12V 圆口插座 → 自恢复保险丝 → TVS（插反、过压时把保险丝烧断保护后级）→ 降压到 5V（最大 5A）→ 3.3V。"""
    B.place('Connector_BarrelJack', 'BarrelJack_Horizontal', 'J1', 'DC 12V', -10.0, 26.0, 90,
            {'1': 'VIN_RAW', '2': 'GND', '3': 'GND'}, '', 'DC-005 5.5×2.1mm')
    B.place('Fuse', 'Fuse_1812_4532Metric', 'F1', '2A', 2.0, 15.0, 0, {'1': 'VIN_RAW', '2': '+12V'}, '', '1812 自恢复保险丝 2A 16V')
    B.place('Diode_SMD', 'D_SMB', 'D1', 'SMBJ15A', 2.0, 20.0, 0, {'1': '+12V', '2': 'GND'}, '', 'SMBJ15A')
    cap(B, 'C1', '10uF', 8.0, 14.0, 90, '+12V')
    cap(B, 'C2', '10uF', 10.5, 14.0, 90, '+12V')
    cap(B, 'C3', '100nF', 12.8, 14.0, 90, '+12V')
    B.place('Package_TO_SOT_SMD', 'SOT-23-6', 'U1', 'TPS565208', 10.0, 19.0, 0,
            {'1': 'GND', '2': 'SW', '3': '+12V', '4': 'FB5', '5': 'EN5', '6': 'BST'}, '', 'TPS565208DDCR')
    B.place(*C0402, 'C4', '100nF', 10.0, 22.0, 0, {'1': 'BST', '2': 'SW'}, 'C1525', '0402 100nF 16V')
    B.place('Inductor_SMD', 'L_Bourns_SRP7028A_7.3x6.6mm', 'L1', '4.7uH', 17.0, 20.0, 0, {'1': 'SW', '2': '+5V'}, '',
            '4.7µH 7×7mm 饱和电流 ≥6A')
    res(B, 'R1', '56k', 6.0, 23.5, 0, '+5V', 'FB5', '')
    res(B, 'R2', '10k', 6.0, 25.5, 0, 'FB5', 'GND', 'C25744')
    res(B, 'R3', '100k', 15.5, 12.0, 0, '+12V', 'EN5', 'C25741')
    res(B, 'R4', '33k', 18.5, 12.0, 0, 'EN5', 'GND', '')
    for i, y in enumerate((15.0, 18.0, 21.0)):
        cap(B, f'C{5 + i}', '22uF', 24.5, y, 0, '+5V')
    # USB 插座只用来下载程序；没插 12V 时也能从 USB 取一点电（经过二极管，不会倒灌回电脑）
    B.place('Diode_SMD', 'D_SOD-123', 'D2', 'B5819W', 14.0, 28.0, 0, {'1': '+5V', '2': 'VBUS'}, 'C8598', 'B5819W')
    B.place('Package_TO_SOT_SMD', 'SOT-223-3_TabPin2', 'U2', 'AMS1117-3.3', -19.0, 15.0, 0,
            {'1': 'GND', '2': '+3V3', '3': '+5V'}, 'C6186', 'AMS1117-3.3')
    cap(B, 'C8', '10uF', -20.0, 22.0, 0, '+5V')
    cap(B, 'C9', '22uF', -13.0, 15.0, 90, '+3V3')


def usb(B):
    x, y = 4.0, 38.0
    pads = {'A4': 'VBUS', 'B4': 'VBUS', 'A9': 'VBUS', 'B9': 'VBUS', 'A1': 'GND', 'B1': 'GND', 'A12': 'GND', 'B12': 'GND',
            'S1': 'GND', 'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM'}
    B.place('Connector_USB', 'USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'J2', 'USB-C', x, y, 0, pads, 'C165948', 'TYPE-C-31-M-12')
    # 两个 D- 脚夹在两个 D+ 脚中间：先在插座后方把两个 D- 连起来，打孔到背面（和灯珠测试板一样的做法）
    B.track([(x - 0.75, y - 4.05), (x - 0.75, y - 5.05), (x + 0.25, y - 5.05), (x + 0.25, y - 4.05)], 'USB_DM', 0.2)
    B.track([(x - 0.25, y - 5.05), (x - 0.25, y - 6.0)], 'USB_DM', 0.2)
    B.via(x - 0.25, y - 6.0, 'USB_DM')
    # 两组 VBUS 脚也被信号脚隔开：各自打孔到背面，在背面连起来
    for dx in (-2.45, 2.45):
        B.track([(x + dx, y - 4.05), (x + dx, y - 7.1)], 'VBUS', 0.4)
        B.via(x + dx, y - 7.1, 'VBUS')
    B.track([(x - 2.45, y - 7.1), (x + 2.45, y - 7.1)], 'VBUS', 0.4, pcbnew.B_Cu)
    res(B, 'R5', '5.1k', x - 5.5, y - 6.5, 90, 'CC1', 'GND', 'C25905')
    res(B, 'R6', '5.1k', x + 5.5, y - 6.5, 90, 'CC2', 'GND', 'C25905')


def mcu(B):
    """ESP32-S3：管电机、指纹、挂坠无线充、碗沿灯、功放开关，通过滑环上的串口听球里主控的指令。"""
    esp = {'1': 'GND', '40': 'GND', '41': 'GND', '2': '+3V3', '3': 'EN', '27': 'IO0',
           '4': 'LED_DATA', '5': 'MUTE_SENSE', '6': 'AMP_SD', '7': 'QI_EN', '8': 'QI_STAT',
           '9': 'MOT_U', '10': 'MOT_V', '11': 'MOT_W', '12': 'MOT_EN', '13': 'USB_DM', '14': 'USB_DP',
           '17': 'ENC_CS', '18': 'ENC_CLK', '19': 'ENC_DO', '20': 'FP_TXD', '21': 'FP_RXD', '22': 'FP_IRQ',
           '23': 'P4_TX', '24': 'P4_RX', '25': 'P4_SYNC', '38': 'MOT_STBY', '39': 'MOT_FAULT'}
    cx, cy = -28.5, 0.0
    u = B.place('RF_Module', 'ESP32-S3-WROOM-1', 'U3', 'ESP32-S3-WROOM-1-N16R8', cx, cy, 90, esp, 'C2913202', 'ESP32-S3-WROOM-1-N16R8')
    for pad in list(u.Pads()):                   # 封装自带 0.2 mm 散热孔 → 换成 0.3 mm 过孔
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            u.Remove(pad)
    for lx, ly in ((-2.9, 1.76), (-0.1, 1.76), (-2.9, 3.16), (-0.1, 3.16)):
        B.via(cx + ly, cy - lx, 'GND')          # 局部坐标转 90°
    cap(B, 'C10', '10uF', -12.0, -11.0, 0, '+3V3')
    cap(B, 'C11', '100nF', -12.0, -13.5, 0, '+3V3')
    res(B, 'R7', '10k', -18.0, -12.5, 0, '+3V3', 'EN', 'C25744')
    B.place(*C0402, 'C12', '1uF', -18.0, -14.5, 0, {'1': 'EN', '2': 'GND'}, 'C52923', '0402 1µF 16V')
    B.place('Button_Switch_SMD', 'SW_Push_1P1T_XKB_TS-1187A', 'SW2', 'RESET', -24.0, 28.0, 0, {'1': 'EN', '2': 'GND'}, 'C318884', 'TS-1187A-B-A-B')
    B.place('Button_Switch_SMD', 'SW_Push_1P1T_XKB_TS-1187A', 'SW3', 'BOOT', -28.0, -20.0, 0, {'1': 'IO0', '2': 'GND'}, 'C318884', 'TS-1187A-B-A-B')
    res(B, 'R8', '10k', -22.0, -14.0, 0, '+3V3', 'IO0', 'C25744')


def mute(B):
    """硬件静音：拨到「静音」，麦克风的电源被开关直接断开，同时这根线点亮碗沿上的红灯。软件改不了。"""
    B.place('Button_Switch_SMD', 'SW_SPDT_PCM12', 'SW1', 'MUTE', 20.0, 34.64, 30,
            {'1': 'MIC_VDD', '2': '+3V3', '3': 'MUTE_LED'}, '', 'MSK-12C02 拨动开关')
    cap(B, 'C13', '1uF', 26.0, 27.0, 0, 'MIC_VDD')
    res(B, 'R9', '10k', 19.0, 27.0, 0, 'MIC_VDD', 'MUTE_SENSE', 'C25744')
    res(B, 'R10', '100k', 22.5, 27.0, 0, 'MUTE_SENSE', 'GND', 'C25741')


def audio(B):
    """喇叭：球里主控通过滑环送来 I2S 数字声音，MAX98357A 直接变成 3 W 推喇叭。"""
    B.place('Package_DFN_QFN', 'TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm', 'U5', 'MAX98357A', 24.0, 6.0, 0,
            {'1': 'SPK_DATA', '3': 'GND', '4': 'AMP_SDM', '7': '+5V', '8': '+5V', '9': 'SPK_P', '10': 'SPK_N',
             '11': 'GND', '14': 'I2S_WS', '15': 'GND', '16': 'I2S_BCLK', '17': 'GND'}, '', 'MAX98357AETE+T')
    res(B, 'R11', '470k', 20.0, 9.0, 0, 'AMP_SD', 'AMP_SDM', '')   # 470k + 芯片内部 100k → 左右声道混合
    cap(B, 'C14', '10uF', 24.0, 1.5, 0, '+5V')
    cap(B, 'C15', '100nF', 20.5, 3.0, 0, '+5V')
    B.place(JST, 'JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal', 'J5', 'SPEAKER', 36.0, 4.0, 90,
            {'1': 'SPK_P', '2': 'SPK_N'}, '', 'PH2.0 2P 卧贴')


def motor(B):
    """云台无刷电机：STSPIN233 三路半桥，ESP32 输出三路 PWM 做 FOC 控制，编码器测转角。"""
    B.place('Package_DFN_QFN', 'VQFN-16-1EP_3x3mm_P0.5mm_EP1.8x1.8mm', 'U6', 'STSPIN233', 16.0, -16.0, 0,
            {'1': 'MOT_U', '15': 'MOT_V', '11': 'MOT_W', '2': 'MOT_EN', '16': 'MOT_EN', '12': 'MOT_EN',
             '3': 'PH_U', '7': 'PH_V', '10': 'PH_W', '4': 'GND', '8': 'GND', '9': 'GND', '5': '+5V', '6': 'GND', '17': 'GND',
             '13': 'MOT_FAULT', '14': 'MOT_STBY'}, '', 'STSPIN233')
    # ENU 脚夹在 INU 和 OUTU 中间，自动布线进不去：先往外引一小段、打个孔
    B.track([(14.5125, -16.25), (13.2, -16.25)], 'MOT_EN', 0.2)
    B.via(13.2, -16.25, 'MOT_EN')
    cap(B, 'C16', '10uF', 20.5, -16.0, 90, '+5V')
    cap(B, 'C17', '100nF', 16.0, -12.5, 0, '+5V')
    res(B, 'R12', '10k', 12.0, -12.5, 0, '+3V3', 'MOT_FAULT', 'C25744')
    res(B, 'R13', '100k', 12.0, -19.5, 0, 'MOT_STBY', 'GND', 'C25741')     # 开机默认待机，电机不乱动
    B.place(JST, 'JST_PH_S3B-PH-SM4-TB_1x03-1MP_P2.00mm_Horizontal', 'J6', 'MOTOR', 14.0, -30.0, 180,
            {'1': 'PH_U', '2': 'PH_V', '3': 'PH_W'}, '', 'PH2.0 3P 卧贴')
    B.place(JST, 'JST_SH_SM05B-SRSS-TB_1x05-1MP_P1.00mm_Horizontal', 'J7', 'ENCODER', 0.0, -20.0, 180,
            {'1': '+3V3', '2': 'GND', '3': 'ENC_CS', '4': 'ENC_CLK', '5': 'ENC_DO'}, '', 'SH1.0 5P 卧贴')


def periph(B):
    """碗沿灯电平转换、指纹、挂坠无线充开关。"""
    B.place('Package_TO_SOT_SMD', 'SOT-23-5', 'U4', '74AHCT1G125', 28.0, -6.0, 0,
            {'1': 'GND', '2': 'LED_DATA', '3': 'GND', '4': 'LED_Y', '5': '+5V'}, '', 'SN74AHCT1G125DBVR')
    cap(B, 'C18', '100nF', 28.0, -9.0, 0, '+5V')
    res(B, 'R14', '33', 32.0, -5.05, 0, 'LED_Y', 'RIM_LED', 'C25105')
    B.place(JST, 'JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal', 'J8', 'FINGERPRINT', 2.0, -34.0, 180,
            {'1': '+3V3', '2': 'GND', '3': 'FP_RXD', '4': 'FP_TXD', '5': 'FP_IRQ', '6': '+3V3'}, '', 'SH1.0 6P 卧贴')
    res(B, 'R15', '100k', 2.0, -29.0, 0, 'FP_IRQ', 'GND', 'C25741')
    # 挂坠无线充：P 沟道 MOS 管做开关，ESP32 打开 / 关掉（大电流时可以先关掉无线充，给电机和喇叭让电）
    B.place('Package_TO_SOT_SMD', 'SOT-23', 'Q1', 'AO3401A', -22.0, -23.5, 0, {'1': 'QI_G', '2': '+5V', '3': 'QI_5V'}, '', 'AO3401A')
    B.place('Package_TO_SOT_SMD', 'SOT-23', 'Q2', '2N7002', -16.0, -23.5, 0, {'1': 'QI_EN', '2': 'GND', '3': 'QI_G'}, '', '2N7002')
    res(B, 'R16', '100k', -22.0, -20.0, 0, 'QI_G', '+5V', 'C25741')
    res(B, 'R17', '100k', -16.0, -20.0, 0, 'QI_EN', 'GND', 'C25741')
    cap(B, 'C19', '10uF', -26.5, -26.0, 90, 'QI_5V')
    res(B, 'R18', '10k', -10.0, -24.0, 0, 'QI_ST_RAW', 'QI_STAT', 'C25744')   # 状态线分压：5V 也能安全进 ESP32
    res(B, 'R19', '22k', -10.0, -26.0, 0, 'QI_STAT', 'GND', '')
    B.place(JST, 'JST_PH_S3B-PH-SM4-TB_1x03-1MP_P2.00mm_Horizontal', 'J9', 'QI', -12.0, -33.5, 180,
            {'1': 'QI_5V', '2': 'GND', '3': 'QI_ST_RAW'}, '', 'PH2.0 3P 卧贴')


def links(B):
    """滑环（去球里）和碗沿板的接口。"""
    B.place(JST, 'JST_PH_S4B-PH-SM4-TB_1x04-1MP_P2.00mm_Horizontal', 'J11', 'RING PWR', 0.0, 6.0, 0,
            {'1': '+5V', '2': '+5V', '3': 'GND', '4': 'GND'}, '', 'PH2.0 4P 卧贴')
    B.place(JST, 'JST_SH_SM08B-SRSS-TB_1x08-1MP_P1.00mm_Horizontal', 'J12', 'RING SIG', 0.0, -5.0, 0,
            {'1': 'I2S_BCLK', '2': 'I2S_WS', '3': 'MIC_D0', '4': 'MIC_D1', '5': 'SPK_DATA', '6': 'P4_TX', '7': 'P4_RX', '8': 'P4_SYNC'},
            '', 'SH1.0 8P 卧贴')
    B.place(JST, 'JST_SH_SM10B-SRSS-TB_1x10-1MP_P1.00mm_Horizontal', 'J10', 'RIM', 29.0, -17.0, 90,
            {'1': '+5V', '2': 'GND', '3': 'MIC_VDD', '4': 'MUTE_LED', '5': 'M_BCLK', '6': 'M_WS',
             '7': 'MIC_D0', '8': 'MIC_D1', '9': 'RIM_LED', '10': 'GND'}, '', 'SH1.0 10P 卧贴')
    # 麦克风时钟缓冲：由 MIC_VDD 供电。拨到静音时它和麦克风一起断电，球里送来的时钟到这里就停了，
    # 麦克风不会经过时钟线被「偷偷」供上电（74LVC 断电时输入端不倒灌）
    B.place('Package_TO_SOT_SMD', 'SOT-363_SC-70-6', 'U7', '74LVC2G34', 23.5, -21.5, 0,
            {'1': 'I2S_BCLK', '2': 'GND', '3': 'I2S_WS', '4': 'M_WS', '5': 'MIC_VDD', '6': 'M_BCLK'}, '', '74LVC2G34GW')
    cap(B, 'C20', '100nF', 23.5, -24.5, 0, 'MIC_VDD')


HOLES = [(37.5 * math.cos(math.radians(a)), 37.5 * math.sin(math.radians(a))) for a in (-125, 35, 145)]


def qfn_ground(B):
    """QFN 芯片：接地脚往里拉到中间的散热焊盘，散热焊盘上打过孔到地层。"""
    for ref in ('U5', 'U6'):
        fp = B.b.FindFootprintByReference(ref)
        cx, cy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
        for p in fp.Pads():
            if p.GetNetname() == 'GND' and p.GetNumber() != '17':
                px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
                # 只沿引脚方向往里拉（不走斜线，免得蹭到旁边的引脚），伸进散热焊盘 0.3 mm 就算连上
                if abs(px - cx) > abs(py - cy):
                    B.track([(px, py), (cx + math.copysign(0.3, px - cx), py)], 'GND', 0.25)
                else:
                    B.track([(px, py), (px, cy + math.copysign(0.3, py - cy))], 'GND', 0.25)
        for dx, dy in ((0, 0),) if ref == 'U5' else ((-0.45, -0.45), (0.45, -0.45), (-0.45, 0.45), (0.45, 0.45)):
            B.via(cx + dx, cy + dy, 'GND', drill=0.3, size=0.5 if ref == 'U6' else 0.6)


def fanout(B):
    """每个接地 / 5V 的贴片焊盘旁边打一个过孔连到内层平面（自动布线不会做这一步）。"""
    pads = [p for fp in B.b.GetFootprints() for p in fp.Pads()]
    boxes = []
    for p in pads:
        bb = p.GetBoundingBox()
        boxes.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()), p.GetNetname(), p))
    vias = []
    for v in B.b.GetTracks():
        if isinstance(v, pcbnew.PCB_VIA):
            vias.append((pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y)))

    def dist_box(x, y, b):
        return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))

    def ok(x, y, net, pad):
        if math.hypot(x, y) > R - 1.2:
            return False
        if x < -34.0 and abs(y) < 10.5:                     # 天线禁区
            return False
        if -40.0 < x < -16.0 and abs(y) < 8.5 and not (-29.0 < x < -27.0 and abs(y) < 2.5):   # 模组底下
            return False
        for b in boxes:
            if b[5] is pad:
                continue
            if dist_box(x, y, b) < 0.3 + (0.2 if b[4] != net else 0.05):
                return False
        for hx, hy in HOLES:
            if math.hypot(x - hx, y - hy) < 3.6:
                return False
        return all(math.hypot(x - vx, y - vy) >= 0.85 for vx, vy in vias)

    def path_ok(x0, y0, x1, y1, net, pad):
        for k in range(1, 10):
            x, y = x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10
            for b in boxes:
                if b[5] is not pad and b[4] != net and dist_box(x, y, b) < 0.25:
                    return False
        return True

    for p in pads:
        net = p.GetNetname()
        if net not in ('GND', '+5V') or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        ref = p.GetParent().GetReference()
        if (ref == 'U3' and p.GetNumber() == '41') or (ref in ('U5', 'U6') and net == 'GND'):
            continue
        px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        fx, fy = pcbnew.ToMM(p.GetParent().GetPosition().x), pcbnew.ToMM(p.GetParent().GetPosition().y)
        out = math.atan2(py - fy, px - fx) if (abs(px - fx) + abs(py - fy)) > 1e-3 else 0.0
        half = max(pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)) / 2
        big = net == '+5V' and ref in ('L1', 'J11', 'C5', 'C6', 'C7', 'Q1')
        fine = ref in ('U5', 'U6')
        n_vias = 2 if big else 1
        done = 0
        for d in (half + 0.55, half + 0.9, half + 1.4, half + 2.0, half + 2.8):
            for k in range(16):
                a = out + (k + 1) // 2 * (1 if k % 2 else -1) * math.pi / 8
                x, y = px + d * math.cos(a), py + d * math.sin(a)
                if ok(x, y, net, p) and path_ok(px, py, x, y, net, p):
                    B.track([(px, py), (x, y)], net, 0.5 if big else 0.25 if fine else 0.3)
                    B.via(x, y, net)
                    vias.append((x, y))
                    done += 1
                    if done == n_vias:
                        break
            if done == n_vias:
                break
        if not done:
            print('fanout 失败：', ref, p.GetNumber(), net)


def edge_ring(B):
    """板边一圈 0.8 mm 宽不许走线（自动布线会贴着板边走）。铺铜不受影响。"""
    z = pcbnew.ZONE(B.b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowCopperPour(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in circle_pts(R + 1.0, 120):
        ol.Append(MM(x), MM(y))
    ol.NewHole()
    for x, y in circle_pts(R - 0.8, 120):
        ol.Append(MM(x), MM(y), 0, 0)
    B.b.Add(z)


POWER_NETS = {'VIN_RAW': 1.0, '+12V': 1.0, 'SW': 1.0, 'PH_U': 0.5, 'PH_V': 0.5, 'PH_W': 0.5, 'SPK_P': 0.6, 'SPK_N': 0.6,
              'QI_5V': 0.8, 'VBUS': 0.3, '+3V3': 0.4, 'MIC_VDD': 0.3}


def main():
    B = Builder()
    edge(B)
    power(B)
    usb(B)
    mcu(B)
    mute(B)
    audio(B)
    motor(B)
    periph(B)
    links(B)
    for i, (x, y) in enumerate(HOLES):
        B.place('MountingHole', 'MountingHole_3.2mm_M3', f'H{i + 1}', 'M3', x, y)
    qfn_ground(B)
    fanout(B)
    keepout(B, ANTENNA, copper=True)
    edge_ring(B)
    full = circle_pts(R, 120)
    B.zone(pcbnew.In1_Cu, 'GND', full)
    B.zone(pcbnew.In2_Cu, '+5V', full)
    B.zone(pcbnew.B_Cu, 'GND', full)
    B.text('IF BASE v0.1', -6.0, -26.0, 1.2)
    B.text('12V', -18.0, 34.0, 1.2)
    B.text('USB', 12.0, 32.0, 1.0)
    B.text('MUTE', 27.0, 27.5, 1.0)
    B.text('RESET', -24.0, 32.0, 1.0)
    B.text('BOOT', -24.0, -21.5, 1.0)
    B.text('IF / EVE  -  base board v0.1', 0, 0, 1.6, pcbnew.B_SilkS)
    out = HERE / 'base_board.kicad_pcb'
    B.b.Save(str(out))
    board = pcbnew.LoadBoard(str(out))
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(out))
    dsn = out.with_suffix('.dsn')
    pcbnew.ExportSpecctraDSN(board, str(dsn))
    text = dsn.read_text(encoding='utf-8')
    for inner in ('In1.Cu', 'In2.Cu'):
        text = text.replace(f'(layer {inner}\n      (type signal)', f'(layer {inner}\n      (type power)')
    # 大电流的线加粗：在 DSN 里给这些网络单独建一个线宽规则
    classes = ''.join(f'\n    (class pw_{i} "{n}"\n      (circuit\n        (use_via "Via[0-3]_600:300_um")\n      )\n      (rule\n        (width {int(w * 1000)})\n        (clearance 200)\n      )\n    )'
                      for i, (n, w) in enumerate(POWER_NETS.items()))
    i = text.index('    (class kicad_default')
    text = text[:i] + classes.lstrip('\n') + '\n' + text[i:]
    dsn.write_text(text, encoding='utf-8')
    (HERE / 'parts.tsv').write_text('\n'.join('\t'.join(p) for p in B.parts), encoding='utf-8')
    print('saved', out.name, len(B.parts), 'parts')


if __name__ == '__main__':
    main()
