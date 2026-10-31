// 首页：平时只有一句「一切正常」；有事时环境光变琥珀，上面浮出要你处理的事，点一下就办
import * as Clipboard from 'expo-clipboard';
import * as Haptics from 'expo-haptics';
import * as SMS from 'expo-sms';
import { useState } from 'react';
import { Image, Linking, Modal, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { Api, Pending, PhoneTask, Status } from '../api';
import { verifyOwner } from '../confirm';
import { C, yuan } from '../theme';
import { Ambient, Button, Glass, Hint, Row, s } from '../ui';

function headline(st: Status | null, tasks: PhoneTask[]) {
  if (!st) return { title: '正在连接…', sub: '' };
  const n = st.pending.length + tasks.length;
  if (n) return { title: n === 1 ? '有一件事' : `有 ${n} 件事`, sub: '等你点一下' };
  if (!st.sphere.online) return { title: '伊芙不在线', sub: '球没连上网：看看家里的 Wi-Fi 和电源' };
  return { title: '一切正常', sub: '伊芙在家 · 没有需要你做的事' };
}

function pendantText(st: Status | null) {
  const p = st?.pendant;
  if (!p || (!p.online && p.battery == null)) return { big: '—', sub: '还没连上' };
  return {
    big: p.battery == null ? '—' : `${p.battery}%`,
    sub: p.docked ? '在底座上充电' : !p.online ? '好一阵没消息了' : p.earphone ? '戴着耳机' : '在你身上',
  };
}

export default function Home({ api, status, tasks, onTaskDone, refresh, openActions }: {
  api: Api; status: Status | null; tasks: PhoneTask[]; onTaskDone: (id: string) => void; refresh: () => void; openActions: () => void;
}) {
  const inset = useSafeAreaInsets();
  const [open, setOpen] = useState<Pending | null>(null);
  const [task, setTask] = useState<PhoneTask | null>(null);
  const h = headline(status, tasks);
  const busy = !!status && status.pending.length + tasks.length > 0;
  const pd = pendantText(status);

  return (
    <Ambient tone={busy ? 'amber' : 'warm'}>
      <ScrollView contentContainerStyle={{ paddingTop: inset.top + 12, paddingBottom: inset.bottom + 110, paddingHorizontal: 16, gap: 12 }}>
        {status?.pending.map((p) => (
          <Banner key={p.id} title={p.kind === 'payment' ? '等你付款确认' : '等你确认'} text={p.summary} action="处理" onPress={() => setOpen(p)} />
        ))}
        {tasks.map((t) => (
          <Banner key={t.id} title={`帮你发${t.payload.channel}`} text={`给${t.payload.to}：${t.payload.text}`} action="发" onPress={() => setTask(t)} />
        ))}

        <View style={{ alignItems: 'center', marginTop: busy ? 4 : 24 }}>
          <Image source={require('../../assets/eve.png')} style={{ width: busy ? 150 : 210, height: busy ? 158 : 220 }} resizeMode="contain" accessibilityLabel="伊芙" />
          <Text style={{ color: C.text, fontSize: 26, fontWeight: '700', marginTop: 8 }}>{h.title}</Text>
          <Text style={{ color: C.sub, fontSize: 14, marginTop: 4 }}>{h.sub}</Text>
        </View>

        <View style={{ flexDirection: 'row', gap: 12 }}>
          <Glass style={{ flex: 1, padding: 16, gap: 4 }}>
            <Text style={s.label}>余额</Text>
            <Text style={s.big}>{yuan(status?.balance_fen)}</Text>
            <Text style={s.label}>{status ? (status.auto_topup ? '自动充值已开' : '自动充值关着') : ''}</Text>
          </Glass>
          <Glass style={{ flex: 1, padding: 16, gap: 4 }}>
            <Text style={s.label}>挂坠</Text>
            <Text style={s.big}>{pd.big}</Text>
            <Text style={s.label}>{pd.sub}</Text>
          </Glass>
        </View>

        <Glass>
          <Row title="她做过的事" onPress={openActions} last />
        </Glass>
        <Hint>日常的事直接跟伊芙说。这里只放要你点头的事。</Hint>
      </ScrollView>

      <ConfirmSheet api={api} item={open} onClose={() => { setOpen(null); refresh(); }} />
      <SendSheet api={api} task={task} onClose={(done) => { if (done && task) onTaskDone(task.id); setTask(null); }} />
    </Ambient>
  );
}

function Banner({ title, text, action, onPress }: { title: string; text: string; action: string; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button">
      <Glass style={{ flexDirection: 'row', alignItems: 'center', padding: 14, gap: 12, borderColor: 'rgba(255,194,51,0.55)' }}>
        <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: C.amber }} />
        <View style={{ flex: 1 }}>
          <Text style={{ color: C.text, fontWeight: '600', fontSize: 15 }}>{title}</Text>
          <Text style={{ color: C.sub, fontSize: 13 }} numberOfLines={2}>{text}</Text>
        </View>
        <View style={{ backgroundColor: C.amber, borderRadius: 14, paddingHorizontal: 14, paddingVertical: 6 }}>
          <Text style={{ color: C.primaryText, fontWeight: '700' }}>{action}</Text>
        </View>
      </Glass>
    </Pressable>
  );
}

function Sheet({ visible, onClose, children }: { visible: boolean; onClose: () => void; children: React.ReactNode }) {
  const inset = useSafeAreaInsets();
  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.5)' }} onPress={onClose} accessibilityLabel="关闭" />
      <View style={{ backgroundColor: '#1C1C1E', borderTopLeftRadius: 28, borderTopRightRadius: 28, padding: 20, paddingBottom: inset.bottom + 20, gap: 14 }}>
        {children}
      </View>
    </Modal>
  );
}

// 等你确认：付款只认指纹 / 面容；发消息也在手机上过一下，免得别人拿着你的手机点
function ConfirmSheet({ api, item, onClose }: { api: Api; item: Pending | null; onClose: () => void }) {
  const [busy, setBusy] = useState<'' | 'ok' | 'no'>('');
  const [msg, setMsg] = useState('');
  async function ok() {
    if (!item) return;
    setMsg('');
    const v = await verifyOwner(item.kind === 'payment' ? `付款 ${yuan(item.amount_fen)}` : '确认让伊芙去办');
    if (!v.ok) return setMsg(v.error);
    setBusy('ok');
    try {
      await api.confirm(item.id, v.method);
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      onClose();
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setBusy('');
    }
  }
  async function no() {
    if (!item) return;
    setBusy('no');
    try {
      await api.cancel(item.id);
      onClose();
    } catch (e) {
      setMsg((e as Error).message);
    } finally {
      setBusy('');
    }
  }
  return (
    <Sheet visible={!!item} onClose={() => { setMsg(''); onClose(); }}>
      <Text style={{ color: C.amber, fontWeight: '700' }}>{item?.kind === 'payment' ? '等你付款确认' : '等你确认'}</Text>
      <Text style={{ color: C.text, fontSize: 20, fontWeight: '600', lineHeight: 28 }}>{item?.summary}</Text>
      {item?.amount_fen ? <Text style={s.big}>{yuan(item.amount_fen)}</Text> : null}
      {msg ? <Text style={{ color: C.pink }}>{msg}</Text> : null}
      <View style={{ flexDirection: 'row', gap: 12 }}>
        <View style={{ flex: 1 }}><Button title="不用了" kind="glass" onPress={no} busy={busy === 'no'} /></View>
        <View style={{ flex: 1 }}><Button title={Platform.OS === 'ios' ? '面容确认' : '指纹确认'} kind="amber" onPress={ok} busy={busy === 'ok'} /></View>
      </View>
    </Sheet>
  );
}

// 伊芙要帮你发的消息（你已经说过「确认」）：短信直接打开发短信的界面；
// 微信没有给别的 App 用的发送接口，也不做模拟点击（会被判外挂）：复制好内容、打开微信，你粘贴发出去
function SendSheet({ api, task, onClose }: { api: Api; task: PhoneTask | null; onClose: (done: boolean) => void }) {
  const [msg, setMsg] = useState('');
  const [step, setStep] = useState<'start' | 'opened'>('start');
  const p = task?.payload;
  async function report(ok: boolean, route: string, error?: string) {
    if (!task) return;
    try {
      await api.phoneResult(task.id, ok, route, error);
      setStep('start');
      setMsg('');
      onClose(true);
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  async function sms() {
    if (!p) return;
    if (!(await SMS.isAvailableAsync())) return setMsg('这台手机发不了短信');
    const r = await SMS.sendSMSAsync([], p.text);
    if (r.result === 'sent') report(true, '短信');
    else if (r.result === 'cancelled') setMsg('没发：可以再点一次');
    else setStep('opened');   // 安卓不告诉结果：让你自己说发没发
  }
  async function wechat() {
    if (!p) return;
    await Clipboard.setStringAsync(p.text);
    setStep('opened');
    Linking.openURL('weixin://').catch(() => setMsg('打不开微信：内容已经复制好了，自己打开微信粘贴'));
  }
  return (
    <Sheet visible={!!task} onClose={() => { setStep('start'); setMsg(''); onClose(false); }}>
      <Text style={{ color: C.amber, fontWeight: '700' }}>帮你发{p?.channel}</Text>
      <Text style={{ color: C.sub }}>给 {p?.to}</Text>
      <Glass style={{ padding: 16 }}><Text style={{ color: C.text, fontSize: 17, lineHeight: 25 }} selectable>{p?.text}</Text></Glass>
      {msg ? <Text style={{ color: C.pink }}>{msg}</Text> : null}
      {step === 'start' ? (
        p?.channel === '短信' ? <Button title="打开短信" kind="amber" onPress={sms} /> : <Button title="复制内容并打开微信" kind="amber" onPress={wechat} />
      ) : (
        <>
          <Hint>{p?.channel === '微信' ? `在微信里找到「${p?.to}」，粘贴发送。` : ''}发完回来点一下，伊芙好记下来。</Hint>
          <View style={{ flexDirection: 'row', gap: 12 }}>
            <View style={{ flex: 1 }}><Button title="没发" kind="glass" onPress={() => report(false, p?.channel ?? '', '主人没发')} /></View>
            <View style={{ flex: 1 }}><Button title="发好了" onPress={() => report(true, `${p?.channel}（手动粘贴）`)} /></View>
          </View>
        </>
      )}
    </Sheet>
  );
}
