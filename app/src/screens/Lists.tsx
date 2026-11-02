// 设置里的几张清单：她做过的事（能撤销的可以撤）、记忆（每条都能删）、设备钥匙、已登录的手机、紧急联系人
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';

import type { Action, Api, AppToken, DeviceKey, EmergencyContact, Memory, Voiceprint } from '../api';
import { C } from '../theme';
import { Check, DoneButton, useLinkedChecks } from '../motion';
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
  // 按类别分组；组头的勾 = 这组全勾 / 全不勾 / 半选，最上面「全选」同理（勾选联动）
  const groups = useMemo(() => {
    const by: Record<string, Memory[]> = {};
    (l.items ?? []).forEach((m) => { (by[m.category] ??= []).push(m); });
    return Object.entries(by).map(([key, items]) => ({ key, items }));
  }, [l.items]);
  const ck = useLinkedChecks(groups);
  const [sure, setSure] = useState(false);
  async function forgetSelected() {
    const ids = [...ck.selected];
    for (const id of ids) await api.forget(id);
  }
  return (
    <Page title="她记得的事" onBack={onBack}>
      <Hint>每条都能删，删了就真没了。勾上要删的（勾组名 = 整组），再点下面的按钮。也可以直接跟伊芙说「忘掉……」。</Hint>
      {l.err ? <Text style={{ color: C.pink }}>{l.err}</Text> : null}
      {l.items?.length ? (
        <>
          <Glass style={{ paddingHorizontal: 16, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <Check value={ck.allState} onChange={ck.setAll} label="全选" />
            <Text style={{ color: C.text, fontSize: 16, flex: 1 }}>全选</Text>
            <Text style={{ color: C.sub, fontVariant: ['tabular-nums'] }}>{ck.count} / {l.items.length}</Text>
          </Glass>
          {groups.map((g) => (
            <Glass key={g.key}>
              <View style={{ paddingHorizontal: 16, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', gap: 12, borderBottomWidth: 0.5, borderBottomColor: C.line }}>
                <Check value={ck.groupState(g.key)} onChange={(v) => ck.setGroup(g.key, v)} label={`${g.key}这一组`} />
                <Text style={{ color: C.text, fontWeight: '700', fontSize: 15, flex: 1 }}>{g.key}</Text>
                <Text style={{ color: C.sub, fontSize: 13 }}>{g.items.length} 条</Text>
              </View>
              {g.items.map((m, i) => (
                <Pressable key={m.id} onPress={() => ck.setItem(m.id, !ck.itemState(m.id))}
                  style={{ paddingLeft: 28, paddingRight: 16, paddingVertical: 11, flexDirection: 'row', alignItems: 'center', gap: 12,
                           borderBottomWidth: i === g.items.length - 1 ? 0 : 0.5, borderBottomColor: C.line }}>
                  <Check value={ck.itemState(m.id)} onChange={(v) => ck.setItem(m.id, v)} label={m.text} />
                  <Text style={{ color: ck.itemState(m.id) ? C.sub : C.text, fontSize: 15, flex: 1 }}>{m.text}</Text>
                </Pressable>
              ))}
            </Glass>
          ))}
          {ck.count ? (sure ? (
            <Glass style={{ padding: 16, gap: 12, borderColor: 'rgba(255,77,77,0.5)' }}>
              <Text style={{ color: C.text, fontSize: 15 }}>让伊芙忘掉这 {ck.count} 条？删了就真没了。</Text>
              <DoneButton title={`忘掉 ${ck.count} 条`} doneTitle="忘掉了" kind="danger" onPress={forgetSelected}
                onDone={() => { setSure(false); ck.clear(); l.reload(); }} />
              <Button title="算了" kind="glass" onPress={() => setSure(false)} />
            </Glass>
          ) : <Button title={`忘掉选中的 ${ck.count} 条`} kind="danger" onPress={() => setSure(true)} />) : null}
        </>
      ) : <Glass><Empty text={l.items ? '还没记住什么' : '正在读…'} /></Glass>}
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

// 紧急联系人：挂坠按住圆顶 10 秒报警时，伊芙把你的位置直接发给这些人（不再问你）
export function Emergency({ api, onBack }: { api: Api; onBack: () => void }) {
  const l = useList<EmergencyContact>(api.emergencyContacts);
  const ask = useAsk();
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [sms, setSms] = useState(false);
  const [server, setServer] = useState<boolean | null>(null);
  useEffect(() => { api.smsStatus().then((r) => setServer(r.server_sms)).catch(() => setServer(false)); }, [api]);
  const save = async (list: EmergencyContact[]) => { await api.setEmergencyContacts(list).catch((e) => l.setErr(e.message)); l.reload(); };
  return (
    <Page title="紧急联系人" onBack={onBack}>
      <Hint>遇到危险时，按住挂坠的圆顶 10 秒（5 秒起灯圈一格格变红、每秒震一下），伊芙马上把你的位置发给下面这些人，不再问你。
        报警后 30 秒里按两下圆顶 = 误报，伊芙会告诉他们没事了。按住 3 秒就松手是关机。</Hint>
      {ask.node}
      {l.err ? <Text style={{ color: C.pink }}>{l.err}</Text> : null}
      <Glass>
        {l.items?.length ? l.items.map((c, i) => (
          <Row key={c.name} title={c.name} detail={`${c.phone ? c.phone + ' · ' : ''}${c.channel} · 删`} last={i === l.items!.length - 1}
            onPress={() => ask.setAsk({ text: `不再把位置发给${c.name}？`, go: () => save(l.items!.filter((x) => x.name !== c.name)) })} />
        )) : <Empty text={l.items ? '还没有：报警时位置发不出去，建议至少设一个' : '正在读…'} />}
      </Glass>
      <Glass style={{ padding: 16, gap: 10 }}>
        <TextInput style={{ color: C.text, fontSize: 16, paddingVertical: 6 }} value={name} onChangeText={setName} placeholder="名字（微信 / 通讯录里的，比如：妈妈）" placeholderTextColor={C.muted} accessibilityLabel="紧急联系人的名字" />
        <TextInput style={{ color: C.text, fontSize: 16, paddingVertical: 6, borderTopWidth: 0.5, borderTopColor: C.line }} value={phone} onChangeText={setPhone}
          placeholder="手机号（建议填：手机不在身边也能发出去）" placeholderTextColor={C.muted} keyboardType="phone-pad" accessibilityLabel="紧急联系人的手机号" />
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Button title="发微信" kind={sms ? 'glass' : 'primary'} onPress={() => setSms(false)} />
          <Button title="发短信" kind={sms ? 'primary' : 'glass'} onPress={() => setSms(true)} />
        </View>
        <DoneButton title="加上" doneTitle="加好了" disabled={!name.trim() || (l.items?.length ?? 0) >= 10}
          onPress={async () => {
            try {
              await api.setEmergencyContacts([...(l.items ?? []), { name: name.trim(), channel: sms ? '短信' : '微信', ...(phone.trim() ? { phone: phone.trim() } : {}) }]);
            } catch (e) { l.setErr((e as Error).message); throw e; }
          }}
          onDone={() => { setName(''); setPhone(''); l.reload(); }} />
      </Glass>
      <Hint>{server
        ? '填了手机号的人，报警时由伊芙的服务器直接发短信，你的手机不在身边、没电也发得出去；选「发微信」的还会让你的手机再发一条微信。'
        : '现在服务器还没开通短信，消息由你的手机发出（微信或短信），所以手机要在身边、开着伊芙 App。先填好手机号，开通后自动改成服务器直接发。'}
        也可以直接跟伊芙说「紧急联系人加上妈妈，手机号 138……」。</Hint>
    </Page>
  );
}
