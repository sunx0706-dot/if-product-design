// 接上自己的智能家居、日历、邮箱：填好以后大脑先试连一下，对了才存（加密存）
import { useCallback, useEffect, useState } from 'react';
import { Text, TextInput, View } from 'react-native';

import type { Api, Integration } from '../api';
import { C } from '../theme';
import { Button, Glass, Hint, Page, Row, s } from '../ui';

type Kind = Integration['kind'];
type Field = { key: string; label: string; placeholder: string; secret?: boolean; keyboard?: 'url' | 'email-address' | 'default' };

export const KINDS: Record<Kind, { title: string; hint: string; fields: Field[] }> = {
  home_assistant: {
    title: '智能家居',
    hint: '接的是你家里的 Home Assistant（米家、HomeKit、Matter 的设备都能经它控制）。地址要从外面能打开，比如 Home Assistant Cloud 给的远程地址；'
      + '令牌在 Home Assistant 里：左下角个人资料 → 安全 → 长期访问令牌 → 创建。',
    fields: [
      { key: 'url', label: '地址', placeholder: 'https://xxxx.ui.nabu.casa', keyboard: 'url' },
      { key: 'token', label: '长期访问令牌', placeholder: '一长串字母', secret: true },
    ],
  },
  caldav: {
    title: '日历',
    hint: 'iCloud：地址填 https://caldav.icloud.com，账号是 Apple ID，密码要在 appleid.apple.com → 登录与安全 → App 专用密码里新建一个（不是登录密码）。'
      + 'QQ 邮箱、Fastmail、Nextcloud 的日历也行，地址看它们的帮助页。',
    fields: [
      { key: 'url', label: '日历服务器', placeholder: 'https://caldav.icloud.com', keyboard: 'url' },
      { key: 'username', label: '账号', placeholder: 'Apple ID / 邮箱', keyboard: 'email-address' },
      { key: 'password', label: 'App 专用密码', placeholder: 'xxxx-xxxx-xxxx-xxxx', secret: true },
    ],
  },
  imap: {
    title: '邮箱',
    hint: '伊芙只看不动：不会标成已读，也不删、不发。QQ 邮箱填 imap.qq.com，163 填 imap.163.com，Gmail 填 imap.gmail.com；'
      + '密码要填邮箱网页版「设置 → 账户」里开 IMAP 时给的授权码，不是登录密码。',
    fields: [
      { key: 'host', label: 'IMAP 服务器', placeholder: 'imap.qq.com', keyboard: 'url' },
      { key: 'username', label: '邮箱', placeholder: 'you@qq.com', keyboard: 'email-address' },
      { key: 'password', label: '授权码', placeholder: '16 位授权码', secret: true },
    ],
  },
};

export default function Connect({ api, kind, onBack }: { api: Api; kind: Kind; onBack: () => void }) {
  const spec = KINDS[kind];
  const [on, setOn] = useState<boolean | null>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const load = useCallback(async () => {
    try {
      setOn((await api.integrations()).some((i) => i.kind === kind));
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
    }
  }, [api, kind]);
  useEffect(() => { load(); }, [load]);

  async function save() {
    setBusy(true);
    setMsg(null);
    try {
      await api.connect(kind, form);
      setForm({});
      setMsg({ ok: true, text: '接好了。现在可以直接跟伊芙说了。' });
      load();
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Page title={spec.title} onBack={onBack}>
      <Glass><Row title="状态" detail={on == null ? '…' : on ? '已接上' : '还没接'} last /></Glass>
      <Hint>{spec.hint}</Hint>
      <Glass>
        {spec.fields.map((f, i) => (
          <View key={f.key} style={{ paddingHorizontal: 16, paddingTop: 10, paddingBottom: 12, borderBottomWidth: i < spec.fields.length - 1 ? 0.5 : 0, borderBottomColor: C.line }}>
            <Text style={s.label}>{f.label}</Text>
            <TextInput value={form[f.key] ?? ''} onChangeText={(t) => setForm((o) => ({ ...o, [f.key]: t }))} placeholder={f.placeholder}
              placeholderTextColor={C.muted} secureTextEntry={f.secret} autoCapitalize="none" autoCorrect={false} keyboardType={f.keyboard ?? 'default'}
              accessibilityLabel={f.label} style={{ color: C.text, fontSize: 16, paddingTop: 4 }} />
          </View>
        ))}
      </Glass>
      {msg ? <Text style={{ color: msg.ok ? C.green : C.pink, paddingHorizontal: 4 }}>{msg.text}</Text> : null}
      <Button title={on ? '换一个重新接' : '接上'} onPress={save} busy={busy} disabled={spec.fields.some((f) => !(form[f.key] ?? '').trim())} />
      {on ? <Button title="断开" kind="danger" onPress={async () => { await api.disconnect(kind).catch(() => {}); setMsg(null); load(); }} /> : null}
    </Page>
  );
}
