// 相册 · 日记：每天一页「今天和你做了什么」——她的一句话、做过的事
import { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';

import type { Api, DiaryDay } from '../api';
import { C } from '../theme';
import { Empty, Glass, Hint, Page } from '../ui';

const DOT: Record<string, string> = { pay: C.amber, message: C.cyan, calendar: '#B69CFF', note: C.sub, home: '#7CFF8A', failed: C.pink, other: C.sub };

export default function Diary({ api, onBack }: { api: Api; onBack: () => void }) {
  const [days, setDays] = useState<DiaryDay[] | null>(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    try {
      setDays(await api.diary());
      setErr('');
    } catch (e) {
      setErr((e as Error).message);
    }
  }, [api]);
  useEffect(() => { load(); }, [load]);

  return (
    <Page title="相册 · 日记" onBack={onBack}>
      <Hint>每天一页：伊芙和你做了什么。</Hint>
      {err ? <Text style={{ color: C.pink }}>{err}</Text> : null}

      {days ? days.map((d) => (
        <Glass key={d.date} style={{ padding: 16, gap: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 8 }}>
            <Text style={{ color: C.text, fontSize: 20, fontWeight: '700' }}>{d.title}</Text>
            <Text style={{ color: C.sub, fontSize: 13 }}>{d.weekday}</Text>
          </View>
          <Text style={{ color: C.text, fontSize: 15, lineHeight: 22 }}>{d.note}</Text>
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
