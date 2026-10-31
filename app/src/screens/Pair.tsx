// 登录：不用账号密码。对伊芙说「绑定手机」，她念一个 6 位配对码，输进来就好
import { useState } from 'react';
import { Image, KeyboardAvoidingView, Platform, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ApiError, pair } from '../api';
import type { Session } from '../session';
import { C } from '../theme';
import { Ambient, Button, Glass, Hint, s } from '../ui';

export default function Pair({ onDone, defaultBase }: { onDone: (s: Session) => void; defaultBase: string }) {
  const inset = useSafeAreaInsets();
  const [base, setBase] = useState(defaultBase);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  async function go() {
    setBusy(true);
    setErr('');
    try {
      onDone(await pair(base, code, Platform.OS === 'ios' ? 'iPhone' : Platform.OS === 'android' ? '安卓手机' : '网页'));
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : '出错了，再试一次');
    } finally {
      setBusy(false);
    }
  }

  return (
    <Ambient>
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined}
        style={{ flex: 1, paddingTop: inset.top + 24, paddingBottom: inset.bottom + 24, paddingHorizontal: 20, justifyContent: 'space-between' }}>
        <View style={{ alignItems: 'center', gap: 10 }}>
          <Image source={require('../../assets/eve.png')} style={{ width: 150, height: 158 }} resizeMode="contain" accessibilityLabel="伊芙" />
          <Text style={[s.h1, { textAlign: 'center' }]}>登录伊芙</Text>
          <Text style={{ color: C.sub, fontSize: 15, textAlign: 'center', lineHeight: 22 }}>
            对伊芙说「绑定手机」，她会念一个 6 位配对码。{'\n'}5 分钟内有效，只能用一次。
          </Text>
        </View>

        <View style={{ gap: 14 }}>
          <Glass>
            <TextInput
              value={code}
              onChangeText={(t) => setCode(t.replace(/\D/g, '').slice(0, 6))}
              placeholder="6 位配对码"
              placeholderTextColor={C.muted}
              keyboardType="number-pad"
              textContentType="oneTimeCode"
              autoComplete="one-time-code"
              style={{ color: C.text, fontSize: 30, letterSpacing: 10, textAlign: 'center', paddingVertical: 18, fontVariant: ['tabular-nums'] }}
              accessibilityLabel="配对码"
            />
          </Glass>
          <Glass>
            <Text style={[s.label, { paddingHorizontal: 16, paddingTop: 10 }]}>伊芙大脑的地址</Text>
            <TextInput
              value={base}
              onChangeText={setBase}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              placeholder="https://eve.example.com"
              placeholderTextColor={C.muted}
              style={{ color: C.text, fontSize: 16, paddingHorizontal: 16, paddingTop: 4, paddingBottom: 12 }}
              accessibilityLabel="伊芙大脑的地址"
            />
          </Glass>
          {err ? <Text style={{ color: C.pink, textAlign: 'center' }}>{err}</Text> : null}
          <Button title="继续" onPress={go} busy={busy} disabled={code.length !== 6 || !base.trim()} />
          <Hint>手机只拿到一把只管你自己的钥匙；丢了手机可以在「设置 → 已登录的手机」里让它退出。</Hint>
        </View>
      </KeyboardAvoidingView>
    </Ambient>
  );
}
