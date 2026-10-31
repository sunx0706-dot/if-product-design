// 设置里的几张清单：她做过的事（能撤销的可以撤）、记忆（每条都能删）、设备钥匙、已登录的手机
import { useCallback, useEffect, useState } from 'react';
import { Text } from 'react-native';

import type { Action, Api, AppToken, DeviceKey, Memory, Voiceprint } from '../api';
import { C } from '../theme';
import { Button, Empty, Glass, Hint, Page, Row } from '../ui';

const when = (t: number) => {
  const d = new Date(t * 1000);
  return `${d.getMonth() + 1}月${d.getDate()}日 ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
};

function useList<T>(load: () => Promise<T[]>) {
  const [items, setItems] = useState<T[] | null>(null);
  const [err, setErr] = useState('');
  const reload = useCallback(async () => {
    try {
      setItems(await load());
      setErr('');
    } catch (e) {
      setErr((e as Error).message);
    }
  }, [load]);
  useEffect(() => { reload(); }, [reload]);
  return { items, err, reload, setErr };
}

// 改动东西的操作一律先问一次：页面里自己弹（不用系统弹窗）
function useAsk() {
  const [ask, setAsk] = useState<{ text: string; go: () => Promise<void> } | null>(null);
  const node = ask ? (
    <Glass style={{ padding: 16, gap: 12, borderColor: 'rgba(255,77,77,0.5)' }}>
      <Text style={{ color: C.text, fontSize: 15 }}>{ask.text}</Text>
      <Button title="确定" kind="danger" onPress={async () => { await ask.go(); setAsk(null); }} />
      <Button title="算了" kind="glass" onPress={() => setAsk(null)} />
    </Glass>
  ) : null;
  return { setAsk, node };
}

export function Actions({ api, onBack }: { api: Api; onBack: () => void }) {
  const l = useList<Action>(api.actions);
  const ask = useAsk();
  return (
    <Page title="她做过的事" onBack={onBack}>
      <Hint>伊芙每改一样东西都记在这里。能撤销的，点一下就撤回。</Hint>
      {ask.node}
      {l.err ? <Text style={{ color: C.pink }}>{l.err}</Text> : null}
      <Glass>
        {l.items?.length ? l.items.map((a, i) => (
          <Row key={a.id} title={a.text} detail={a.undo ? '撤销' : when(a.created)} last={i === l.items!.length - 1}
            onPress={a.undo ? () => ask.setAsk({ text: `撤销「${a.text}」？`, go: async () => { await api.undo(a.id).catch((e) => l.setErr(e.message)); l.reload(); } }) : undefined} />
        )) : <Empty text={l.items ? '还没做过什么' : '正在读…'} />}
      </Glass>
    </Page>
  );
}

export function Memories({ api, onBack }: { api: Api; onBack: () => void }) {
  const l = useList<Memory>(api.memories);
  const ask = useAsk();
  return (
    <Page title="她记得的事" onBack={onBack}>
      <Hint>每条都能删，删了就真没了。也可以直接跟伊芙说「忘掉……」。</Hint>
      {ask.node}
      {l.err ? <Text style={{ color: C.pink }}>{l.err}</Text> : null}
      <Glass>
        {l.items?.length ? l.items.map((m, i) => (
          <Row key={m.id} title={`${m.category} · ${m.text}`} detail="删" last={i === l.items!.length - 1}
            onPress={() => ask.setAsk({ text: `让伊芙忘掉「${m.text}」？`, go: async () => { await api.forget(m.id).catch((e) => l.setErr(e.message)); l.reload(); } })} />
        )) : <Empty text={l.items ? '还没记住什么' : '正在读…'} />}
      </Glass>
    </Page>
  );
}

export function Devices({ api, onBack }: { api: Api; onBack: () => void }) {
  const l = useList<DeviceKey>(api.deviceKeys);
  const ask = useAsk();
  return (
    <Page title="设备" onBack={onBack}>
      <Hint>球和挂坠各有一把自己的钥匙。挂坠丢了，在这里让它的钥匙作废：它就再也拿不到你的消息和命令。</Hint>
      {ask.node}
      {l.err ? <Text style={{ color: C.pink }}>{l.err}</Text> : null}
      <Glass>
        {l.items?.length ? l.items.map((d, i) => (
          <Row key={d.device} title={`设备 ${d.device}`} detail={`钥匙 …${d.tail} · 作废`} last={i === l.items!.length - 1}
            onPress={() => ask.setAsk({ text: `让设备 ${d.device} 的钥匙作废？找回来以后跟伊芙说句话就会重新领一把。`, go: async () => { await api.revokeDevice(d.device).catch((e) => l.setErr(e.message)); l.reload(); } })} />
        )) : <Empty text={l.items ? '还没有设备连上来' : '正在读…'} />}
      </Glass>
    </Page>
  );
}

export function Phones({ api, onBack }: { api: Api; onBack: () => void }) {
  const l = useList<AppToken>(api.appTokens);
  const ask = useAsk();
  return (
    <Page title="已登录的手机" onBack={onBack}>
      <Hint>手机丢了，在这里让它退出。90 天没打开过伊芙的手机会自动退出。</Hint>
      {ask.node}
      {l.err ? <Text style={{ color: C.pink }}>{l.err}</Text> : null}
      <Glass>
        {l.items?.length ? l.items.map((t, i) => (
          <Row key={t.id} title={t.name} detail={`${when(t.created)} 登录 · 退出`} last={i === l.items!.length - 1}
            onPress={() => ask.setAsk({ text: `让「${t.name}」（${when(t.created)} 登录）退出？如果是这台手机，就要重新配对。`, go: async () => { await api.revokeApp(t.id).catch((e) => l.setErr(e.message)); l.reload(); } })} />
        )) : <Empty text={l.items ? '没有' : '正在读…'} />}
      </Glass>
    </Page>
  );
}

export function Voices({ api, onBack }: { api: Api; onBack: () => void }) {
  const l = useList<Voiceprint>(api.voiceprints);
  const ask = useAsk();
  return (
    <Page title="声纹" onBack={onBack}>
      <Hint>伊芙靠声音认人：主人什么都能办，家人只能用基础功能，认不出来的人只能聊天、点歌。
        要录，对伊芙说「记住我的声音」或「记住妈妈的声音」，跟着念三句就好。只存特征、不存录音。</Hint>
      {ask.node}
      {l.err ? <Text style={{ color: C.pink }}>{l.err}</Text> : null}
      <Glass>
        {l.items?.length ? l.items.map((v, i) => (
          <Row key={v.id} title={`${v.name} · ${v.role_name}`} detail={`${when(v.created)} 录 · 删`} last={i === l.items!.length - 1}
            onPress={() => ask.setAsk({ text: `删掉${v.name}的声纹？删了以后${v.name}说话，伊芙就当不认识。`, go: async () => { await api.deleteVoiceprint(v.id).catch((e) => l.setErr(e.message)); l.reload(); } })} />
        )) : <Empty text={l.items ? '还没录过：现在谁跟伊芙说话都当主人' : '正在读…'} />}
      </Glass>
    </Page>
  );
}
