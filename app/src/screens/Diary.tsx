// 相册 · 日记：每天一页「今天和你做了什么」——她的一句话、画过的画（点一下在球或挂坠上再放一次）、做过的事
import { useCallback, useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';

import type { Api, DiaryDay, DiaryPicture } from '../api';
import { C } from '../theme';
import { Button, Empty, Glass, Hint, Page } from '../ui';

// 画的预览动图（带钥匙取回来；同一张只取一次）
const cache = new Map<string, string>();
function Pic({ api, id, size, label }: { api: Api; id: string; size: number; label: string }) {
  const [uri, setUri] = useState(cache.get(id) ?? '');
  useEffect(() => {
    if (uri) return;
    let alive = true;
    api.pictureData(id).then((d) => { cache.set(id, d); if (alive) setUri(d); }).catch(() => {});
    return () => { alive = false; };
  }, [api, id, uri]);
  return <Image source={uri ? { uri } : undefined} style={{ width: size, height: size, borderRadius: size / 2, backgroundColor: '#08080A' }} accessibilityLabel={label} />;
}

const DOT: Record<string, string> = { pay: C.amber, message: C.cyan, calendar: '#B69CFF', note: C.sub, home: '#7CFF8A', failed: C.pink, other: C.sub };

export default function Diary({ api, onBack }: { api: Api; onBack: () => void }) {
  const [days, setDays] = useState<DiaryDay[] | null>(null);
  const [err, setErr] = useState('');
  const [open, setOpen] = useState<DiaryPicture | null>(null);
  const [sent, setSent] = useState('');

  const load = useCallback(async () => {
    try {
      setDays(await api.diary());
      setErr('');
    } catch (e) {
      setErr((e as Error).message);
    }
  }, [api]);
  useEffect(() => { load(); }, [load]);

  const show = async (device: 'sphere' | 'pendant') => {
    if (!open) return;
    try {
      await api.showPicture(open.id, device);
      setSent(device === 'sphere' ? '在球上放了' : '在挂坠上放了');
    } catch (e) {
      setSent((e as Error).message);
    }
  };

  return (
    <Page title="相册 · 日记" onBack={onBack}>
      <Hint>每天一页：伊芙和你做了什么、给你画过什么。画点一下能在球上或挂坠上再放一次。</Hint>
      {err ? <Text style={{ color: C.pink }}>{err}</Text> : null}

      {open ? (
        <Glass style={{ padding: 16, gap: 12, alignItems: 'center' }}>
          <Pic api={api} id={open.id} size={192} label={open.what} />
          <Text style={{ color: C.text, fontSize: 17, fontWeight: '600' }}>{open.what}</Text>
          {sent ? <Text style={{ color: C.cyan }}>{sent}</Text> : null}
          <View style={{ alignSelf: 'stretch', gap: 8 }}>
            <Button title="在球上再放一次" onPress={() => show('sphere')} />
            <Button title="在挂坠上放" kind="glass" onPress={() => show('pendant')} />
            <Button title="收起" kind="glass" onPress={() => { setOpen(null); setSent(''); }} />
          </View>
        </Glass>
      ) : null}

      {days ? days.map((d) => (
        <Glass key={d.date} style={{ padding: 16, gap: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}>
            <Text style={{ color: C.text, fontSize: 20, fontWeight: '700' }}>{d.title}</Text>
            <Text style={{ color: C.sub, fontSize: 13 }}>{d.weekday}</Text>
          </View>
          <Text style={{ color: C.text, fontSize: 15, lineHeight: 22 }}>{d.note}</Text>
          {d.pictures.length ? (
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
              {d.pictures.map((p) => (
                <Pressable key={p.id} onPress={() => { setOpen(p); setSent(''); }} accessibilityRole="button" accessibilityLabel={p.what}
                  style={({ pressed }) => ({ alignItems: 'center', width: 84, opacity: pressed ? 0.6 : 1 })}>
                  <Pic api={api} id={p.id} size={72} label={p.what} />
                  <Text style={{ color: C.sub, fontSize: 11, marginTop: 4 }} numberOfLines={1}>{p.what}</Text>
                </Pressable>
              ))}
            </View>
          ) : null}
          {d.items.map((it, i) => (
            <View key={i} style={{ flexDirection: 'row', gap: 10, alignItems: 'flex-start' }}>
              <Text style={{ color: C.sub, fontSize: 13, width: 42, fontVariant: ['tabular-nums'] }}>{it.time}</Text>
              <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: DOT[it.kind] ?? C.sub, marginTop: 6 }} />
              <Text style={{ color: C.text, fontSize: 14, flex: 1, lineHeight: 20 }}>{it.text}</Text>
            </View>
          ))}
        </Glass>
      )) : <Empty text="正在读…" />}
    </Page>
  );
}
