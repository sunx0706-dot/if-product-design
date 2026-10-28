"""球面灯珠软板的几何：把球面上的灯珠位置「摊平」到软板上。

球：灯珠所在的球面半径 R = 76 mm（球壳内表面 77.5 mm，灯珠离它 1.5 mm，和 Blender 模型一致）。
灯珠一圈一圈沿纬线排，圈和圈之间沿经线 5 mm，同一圈里灯珠间距约 5 mm；从球顶第 1 圈到第 27 圈（碗沿上方），共 1830 颗。
第 17 圈到碗沿每圈固定 96 颗（上下对齐成一列一列，眼睛在这一段）。
球顶最中间那一颗不放（3 片软板在那里碰头）。

整球分成 3 片一模一样的软板，每片管 120°。每片是「鱼骨」：
  - 中间一根竖脊（沿经线），两边伸出 14 条弧形带；每条带放相邻的 2 圈灯珠（最后一条只有 1 圈）。
  - 每条带在球上是一段圆锥面（2 圈之内和球面的差 < 0.2 mm），圆锥面能无褶皱地摊平成一段扇环——这就是软板的形状。
    摊平后，带的中心正好落在竖脊上，往两边越走越往球顶方向弯；相邻的带之间切开一条缝，各自卷起来。

坐标：软板平面上 x 向右（方位角增大），y 向下（离球顶越来越远），单位 mm；竖脊在 x = 0。
"""
import math

R = 76.0                 # 灯珠所在球面半径
PITCH = 5.0
N_ROWS = 27              # 第 1–27 圈
PIECES = 3               # 整球几片软板
SPAN = 360.0 / PIECES    # 每片管多少度
DPHI = PITCH / R         # 相邻两圈的极角差（弧度）
BAND_ROWS = 2


def phi(k):
    """第 k 圈的极角（弧度，从球顶算起）。"""
    return k * DPHI


ALIGN_FROM = 17          # 从第 17 圈到碗沿，每圈都放一样多（96 颗），上下的灯正好一列一列对齐：眼睛就在这一段，
ALIGN_COUNT = 96         # 一格一格像效果图那样整齐（这几圈的间距在 4.5–5.0 mm）


def row_count(k):
    """第 k 圈一整圈有几颗：按 5 mm 间距算，再取 6 的倍数（3 片 × 左右对称）；眼睛那一段固定 96 颗。"""
    if k >= ALIGN_FROM:
        return ALIGN_COUNT
    return max(6, round(2 * math.pi * R * math.sin(phi(k)) / PITCH / 6) * 6)


def bands():
    """每条带：[圈号, ...]。"""
    ks = list(range(1, N_ROWS + 1))
    return [ks[i:i + BAND_ROWS] for i in range(0, len(ks), BAND_ROWS)]


class Band:
    """一条带摊平以后的样子：一段圆锥面 → 扇环。"""

    def __init__(self, rows):
        self.rows = rows
        self.phi_m = sum(phi(k) for k in rows) / len(rows)          # 带中线的极角
        self.s_m = R * self.phi_m                                    # 带中线离球顶的经线弧长 = 在竖脊上的 y
        t = math.tan(self.phi_m)
        self.rho_m = R * t if abs(t) < 1e4 else math.copysign(R * 1e4, t)   # 切于带中线的圆锥，母线上「顶点 → 带中线」的长度
        self.apex_y = self.s_m - self.rho_m                          # 圆锥顶点摊平后的位置（在竖脊延长线上）
        self.k = math.cos(self.phi_m)                                # 方位角 α → 扇形里的角度 β = α · cos(φm)（= 纬圈半径 / 母线长）

    def rho(self, s):
        """离球顶经线弧长为 s 的那一圈，在扇环里的半径（带符号：赤道以下圆锥倒过来，半径为负）。"""
        return self.rho_m + (s - self.s_m)

    def flat(self, s, alpha_deg):
        """球面上（经线弧长 s、相对竖脊的方位角 α）→ 软板平面 (x, y)。"""
        beta = math.radians(alpha_deg) * self.k
        r = self.rho(s)                                              # 赤道以下 r 和 β 都是负的，乘起来 x 方向不变
        return r * math.sin(beta), self.apex_y + r * math.cos(beta)

    def alpha_at(self, p):
        """反过来：软板上一点 → 它所在位置的方位角（度）。"""
        dx, dy = p[0], p[1] - self.apex_y
        beta = math.atan2(dx, dy) if self.rho_m > 0 else math.atan2(-dx, -dy)
        return math.degrees(beta / self.k)

    def tangent(self, s, alpha_deg):
        """沿这一圈、方位角增大的方向（单位向量）。"""
        x0, y0 = self.flat(s, alpha_deg - 0.01)
        x1, y1 = self.flat(s, alpha_deg + 0.01)
        d = math.hypot(x1 - x0, y1 - y0)
        return (x1 - x0) / d, (y1 - y0) / d


def leds():
    """所有灯珠：(带号, 圈号, 第几颗, 方位角 α, x, y, 切向)。方位角相对竖脊，范围 -60° – 60°。"""
    out = []
    for b, rows in enumerate(bands()):
        band = Band(rows)
        for k in rows:
            m = row_count(k) // PIECES
            for i in range(m):
                a = -SPAN / 2 + (i + 0.5) * SPAN / m
                x, y = band.flat(R * phi(k), a)
                out.append((b, k, i, a, x, y, band.tangent(R * phi(k), a)))
    return out


def band_polygon(rows, margin_row=2.3, margin_a=0.25):
    """一条带的外形（扇环），沿圈的方向两端留到 ±(60° − margin_a)。"""
    band = Band(rows)
    s0 = R * phi(rows[0]) - margin_row
    s1 = R * phi(rows[-1]) + margin_row
    a0, a1 = -SPAN / 2 + margin_a, SPAN / 2 - margin_a
    n = 60
    top = [band.flat(s0, a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    bot = [band.flat(s1, a1 - (a1 - a0) * i / n) for i in range(n + 1)]
    return top + bot


if __name__ == '__main__':
    L = leds()
    print('灯珠', len(L), '每片；整球', len(L) * PIECES)
    for rows in bands():
        b = Band(rows)
        print(rows, 'φm=%.1f°' % math.degrees(b.phi_m), 'ρm=%.0f' % b.rho_m, '颗数', sum(row_count(k) // PIECES for k in rows))
    xs = [p[4] for p in L]
    ys = [p[5] for p in L]
    print('范围 x %.1f…%.1f  y %.1f…%.1f' % (min(xs), max(xs), min(ys), max(ys)))
