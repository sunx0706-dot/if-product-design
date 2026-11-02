// 伊芙大脑的接口（brain/eve/server.py）。App 只用自己的钥匙（配对得来的 at_…），只能看、改自己的。
import type { Session } from './session';

export type Pending = { id: string; kind: 'payment' | 'message' | string; summary: string; amount_fen?: number | null };
export type Status = {
  name: string;
  balance_fen: number;
  auto_topup: boolean;
  month_spent_fen: number;
  monthly_cap_fen: number | null;
  pending: Pending[];
  sphere: { online: boolean };
  pendant: { online: boolean; docked: boolean; earphone: boolean; battery: number | null };
  live?: Live;
};
// 正在进行的事（桌面小组件、灵动岛用）
export type Live = {
  timers: { label: string; ends_at: number }[];
  nav: { dest: string; next: string; step: number; steps: number } | null;
  music: { title: string; artist: string; status: string } | null;
  face: string;
};
export type User = {
  id: string; name: string; balance_fen: number; monthly_cap_fen: number | null; auto_topup: number;
  auto_topup_below_fen: number | null; auto_topup_amount_fen: number | null; small_task_limit_fen: number; month_spent_fen: number;
};
export type Action = { id: string; text: string; created: number; undo: { type: string } | null };
export type Memory = { id: string; category: string; text: string; created: number };
export type LedgerRow = { id: string; kind: string; amount_fen: number; note: string; created: number };
export type DeviceKey = { device: string; created: number; tail: string };
export type Voiceprint = { id: string; name: string; role: 'owner' | 'family'; role_name: string; created: number };
export type Integration = { kind: 'home_assistant' | 'caldav' | 'imap'; created: number };
export type AppToken = { id: string; name: string; created: number; last_used: number | null };
export type DiaryItem = { time: string; text: string; kind: 'pay' | 'message' | 'calendar' | 'note' | 'home' | 'failed' | 'other' };
export type DiaryPicture = { id: string; what: string; seconds: number; time: string };
export type DiaryDay = { date: string; title: string; weekday: string; note: string; items: DiaryItem[]; pictures: DiaryPicture[] };
export type PhoneTask = { id: string; kind: string; payload: { to: string; channel: string; text: string } };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export function normalizeBase(base: string) {
  let b = base.trim().replace(/\/+$/, '');
  if (b && !/^https?:\/\//.test(b)) b = 'https://' + b;
  return b;
}

async function call<T>(base: string, path: string, init: RequestInit = {}, token?: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(base + path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(init.headers || {}) },
    });
  } catch {
    throw new ApiError(0, '连不上伊芙的大脑，检查一下网络或地址');
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, (body && (body.detail as string)) || `出错了（${res.status}）`);
  return body as T;
}

// 配对：伊芙念的 6 位码换一把 App 钥匙
export async function pair(base: string, code: string, name: string): Promise<Session> {
  const b = normalizeBase(base);
  const r = await call<{ user_id: string; token: string }>(b, '/v1/pair', { method: 'POST', body: JSON.stringify({ code, name }) });
  return { base: b, uid: r.user_id, token: r.token };
}

export function api(s: Session) {
  const u = `/v1/users/${s.uid}`;
  const get = <T>(p: string) => call<T>(s.base, u + p, {}, s.token);
  const send = <T>(method: string, p: string, body?: unknown) =>
    call<T>(s.base, u + p, { method, body: body === undefined ? undefined : JSON.stringify(body) }, s.token);
  return {
    status: () => get<Status>('/status'),
    user: () => get<User>(''),
    setRules: (r: Partial<Pick<User, 'monthly_cap_fen' | 'auto_topup_below_fen' | 'auto_topup_amount_fen'>> & { auto_topup?: boolean }) =>
      send<User>('PATCH', '', r),
    confirm: (pid: string, method: 'fingerprint' | 'face_id') => send<{ ok: boolean; summary: string }>('POST', `/pending/${pid}/confirm`, { method }),
    cancel: (pid: string) => send('POST', `/pending/${pid}/cancel`),
    actions: () => get<Action[]>('/actions'),
    diary: () => get<DiaryDay[]>('/diary?days=30'),
    // 预览动图要带钥匙：先取回来变成 data: 地址再给 <Image>（网页版的图片不能带请求头）
    pictureData: async (pid: string) => {
      const r = await fetch(`${s.base}${u}/pictures/${pid}/preview.gif`, { headers: { Authorization: `Bearer ${s.token}` } });
      if (!r.ok) throw new ApiError(r.status, '预览图没取到');
      const blob = await r.blob();
      return await new Promise<string>((ok, bad) => {
        const fr = new FileReader();
        fr.onload = () => ok(fr.result as string);
        fr.onerror = () => bad(new Error('预览图读不出来'));
        fr.readAsDataURL(blob);
      });
    },
    showPicture: (pid: string, device: 'sphere' | 'pendant') => send('POST', `/pictures/${pid}/show`, { device }),
    undo: (aid: string) => send('POST', `/actions/${aid}/undo`),
    memories: () => get<Memory[]>('/memories'),
    forget: (mid: string) => send('DELETE', `/memories/${mid}`),
    ledger: () => get<LedgerRow[]>('/ledger'),
    topup: (amount_fen: number) => send<User>('POST', '/topup', { amount_fen }),
    deviceKeys: () => get<DeviceKey[]>('/device_keys'),
    revokeDevice: (device: string) => send('DELETE', `/device_keys/${encodeURIComponent(device)}`),
    voiceprints: () => get<Voiceprint[]>('/voiceprints'),
    deleteVoiceprint: (vid: string) => send('DELETE', `/voiceprints/${vid}`),
    integrations: () => get<Integration[]>('/integrations'),
    connect: (kind: Integration['kind'], body: Record<string, string>) => send<{ ok: boolean }>('PUT', `/integrations/${kind}`, body),
    disconnect: (kind: Integration['kind']) => send('DELETE', `/integrations/${kind}`),
    appTokens: () => get<AppToken[]>('/app_tokens'),
    revokeApp: (tid: string) => send('DELETE', `/app_tokens/${tid}`),
    location: (lat: number, lon: number) => send<{ fired: unknown }>('POST', '/location', { lat, lon, coord: 'wgs84' }),
    phoneTasks: () => get<PhoneTask[]>('/phone_tasks'),
    phoneResult: (tid: string, ok: boolean, route?: string, error?: string) => send('POST', `/phone_tasks/${tid}/result`, { ok, route, error }),
  };
}
export type Api = ReturnType<typeof api>;
