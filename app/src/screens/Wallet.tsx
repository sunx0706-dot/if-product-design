// 余额和充值。现在大脑里是模拟充值（还没接支付服务商），按钮上写清楚
import { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';

import type { Api, LedgerRow, User } from '../api';
import { C, yuan } from '../theme';
import { Button, Empty, Glass, Hint, Page, Row, s, Toggle } from '../ui';

const KIND: Record<string, string> = { topup: '充值', usage: '用量', auto_topup: '自动充值', payment: '付款', refund: '退款' };

export default function Wallet({ api, onChanged }: { api: Api; onChanged: () => void }) {
  const [u, setU] = useState<User | null>(null);
  const [rows, setRows] = useState<LedgerRow[]>([]);
  const [busy, setBusy] = useState(0);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    try {
      const [a, b] = await Promise.all([api.user(), api.ledger()]);
      setU(a);
      setRows(b);
      setErr('');
    } catch (e) {
      setErr((e as Error).message);
    }
  }, [api]);
  useEffect(() => { load(); }, [load]);

  async function topup(fen: number) {
    setBusy(fen);
    try {
      await api.topup(fen);
      await load();
      onChanged();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(0);
    }
  }
  async function auto(v: boolean) {
    try {
      setU(await api.setRules({ auto_topup: v }));
      onChanged();
    } catch (e) {
      setErr((e as Error).message);
    }
  }

  return (
    <Page title="余额与充值">
      <Glass style={{ padding: 20, gap: 6 }}>
        <Text style={s.label}>余额</Text>
        <Text style={[s.big, { fontSize: 40 }]}>{yuan(u?.balance_fen)}</Text>
        <Text style={s.label}>
          这个月用了 {yuan(u?.month_spent_fen)}{u?.monthly_cap_fen ? `，上限 ${yuan(u.monthly_cap_fen)}（到了就停）` : ''}
        </Text>
      </Glass>
      <View style={{ flexDirection: 'row', gap: 10 }}>
        {[3000, 5000, 10000].map((f) => (
          <View key={f} style={{ flex: 1 }}><Button title={yuan(f).replace('.00', '')} kind="glass" busy={busy === f} onPress={() => topup(f)} /></View>
        ))}
      </View>
      <Hint>试用阶段：充值是模拟的，不会真的扣钱（还没接支付）。</Hint>
      {err ? <Text style={{ color: C.pink }}>{err}</Text> : null}
      <Glass>
        <Row title="自动充值" right={<Toggle value={!!u?.auto_topup} onChange={auto} />} />
        <Row title="余额低于" detail={yuan(u?.auto_topup_below_fen)} />
        <Row title="每次充" detail={yuan(u?.auto_topup_amount_fen)} />
        <Row title="不用问我的小事" detail={`${yuan(u?.small_task_limit_fen)} 以内`} last />
      </Glass>
      <Hint>这些数字跟伊芙说就能改，比如「每个月最多花两百」。</Hint>
      <Text style={[s.label, { marginTop: 6, paddingHorizontal: 4 }]}>明细</Text>
      <Glass>
        {rows.length ? rows.slice(0, 50).map((r, i) => (
          <Row key={r.id} title={`${KIND[r.kind] ?? r.kind}${r.note ? ' · ' + r.note : ''}`}
            detail={`${r.amount_fen > 0 ? '+' : ''}${yuan(r.amount_fen)}`} last={i === Math.min(rows.length, 50) - 1} />
        )) : <Empty text="还没有记录" />}
      </Glass>
    </Page>
  );
}
