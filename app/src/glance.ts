// 手机桌面小组件 + 灵动岛（iPhone）/ 进行中的通知（安卓）：每次拿到大脑的状态就更新一遍。
//   小组件：她此刻的表情、一句话（一切正常 / 有几件事等你点头）、余额、挂坠电量；在计时就显示倒计时
//   灵动岛：等你确认（付款、发消息）、计时（沙漏、煮面）、步行导航。大脑那边已经没有的就关掉。
import * as Glance from '../modules/eve-glance';
import type { ActivityState } from '../modules/eve-glance';
import type { Status } from './api';
import { yuan } from './theme';

export function headline(st: Status | null, extra = 0) {
  if (!st) return { title: '正在连接…', sub: '' };
  const n = st.pending.length + extra;
  if (n) return { title: n === 1 ? '有一件事' : `有 ${n} 件事`, sub: '等你点一下' };
  if (!st.sphere.online) return { title: '伊芙不在线', sub: '球没连上网：看看家里的 Wi-Fi 和电源' };
  return { title: '一切正常', sub: '伊芙在家 · 没有需要你做的事' };
}

export function wanted(st: Status): Record<string, ActivityState> {
  const out: Record<string, ActivityState> = {};
  const face = st.live?.face ?? 'calm';
  const p = st.pending[0];
  if (p) {
    out[`confirm-${p.id}`] = {
      kind: 'confirm', face: 'confirm', title: p.kind === 'payment' ? '等你付款确认' : '等你确认',
      detail: st.pending.length > 1 ? `${p.summary}（还有 ${st.pending.length - 1} 件）` : p.summary,
    };
  }
  const t = st.live?.timers?.[0];
  if (t) {
    out[`timer-${Math.round(t.ends_at)}`] = { kind: 'timer', face, title: t.label, detail: '伊芙在帮你计时', endsAt: t.ends_at };
  } else if (st.live?.nav) {
    const n = st.live.nav;
    out.nav = { kind: 'nav', face, title: `去${n.dest}`, detail: n.next || '直走', endsAt: null };
  }
  return out;
}

export async function syncGlance(st: Status | null, extraTasks = 0) {
  if (!Glance.supported || !st) return;
  const h = headline(st, extraTasks);
  const pd = st.pendant;
  const t = st.live?.timers?.[0];
  Glance.setGlance({
    face: st.live?.face ?? 'calm', title: h.title, sub: h.sub, pending: st.pending.length + extraTasks,
    balance: yuan(st.balance_fen), pendant: pd.battery == null ? '' : `${pd.battery}%`,
    timerLabel: t?.label ?? null, timerEnd: t?.ends_at ?? null, updated: Date.now() / 1000,
  });
  if (!Glance.activitiesSupported()) return;
  const want = wanted(st);
  for (const [id, s] of Object.entries(want)) await Glance.startActivity(id, s).catch(() => {});
  for (const id of Glance.activeIds()) if (!(id in want)) await Glance.endActivity(id).catch(() => {});
}
