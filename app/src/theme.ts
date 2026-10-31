// 和设计稿（tools/build_app.py）同一套颜色：iOS 深色系统色 + 伊芙的青色；确认琥珀、出错粉红、静音红是安全色，不能改
export const C = {
  cyan: '#64D2FF',
  eye: '#56DEFF',
  green: '#30D158',
  amber: '#FFC233',
  pink: '#FF3D8B',
  red: '#FF4D4D',
  text: '#FFFFFF',
  sub: 'rgba(235,235,245,0.6)',
  muted: 'rgba(235,235,245,0.32)',
  line: 'rgba(255,255,255,0.12)',
  primary: '#F5F1EA', // 主按钮：暖白，和底座同色
  primaryText: '#1C1A17',
  card: 'rgba(255,255,255,0.09)',
  card2: 'rgba(255,255,255,0.15)',
  bg: '#0E0E10',
};

// 环境光：平时暖色；有事等你偏琥珀
export const AMBIENT = {
  warm: ['#6C5A48', '#2A2420', '#0E0E10'] as const,
  amber: ['#8A5A18', '#2E2010', '#0E0E10'] as const,
};

export const yuan = (fen: number | null | undefined) => (fen == null ? '—' : `${fen < 0 ? '-' : ''}¥${(Math.abs(fen) / 100).toFixed(2)}`);
