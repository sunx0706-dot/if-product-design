// 共用的小部件：液态玻璃卡片、按钮、列表行、页面标题
import { BlurView } from 'expo-blur';
import { LinearGradient } from 'expo-linear-gradient';
import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Switch, Text, View, type ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AMBIENT, C } from './theme';

export function Ambient({ tone = 'warm', children }: { tone?: keyof typeof AMBIENT; children: ReactNode }) {
  return (
    <View style={{ flex: 1, backgroundColor: C.bg }}>
      <LinearGradient colors={AMBIENT[tone]} locations={[0, 0.45, 1]} style={StyleSheet.absoluteFill} />
      {children}
    </View>
  );
}

export function Glass({ children, style }: { children: ReactNode; style?: ViewStyle }) {
  return (
    <View style={[s.glass, style]}>
      <BlurView intensity={30} tint="dark" style={[StyleSheet.absoluteFill, { zIndex: -1 }]} />
      {children}
    </View>
  );
}

export function Button({ title, onPress, kind = 'primary', busy, disabled }: {
  title: string; onPress: () => void; kind?: 'primary' | 'glass' | 'amber' | 'danger'; busy?: boolean; disabled?: boolean;
}) {
  const bg = { primary: C.primary, glass: C.card2, amber: C.amber, danger: 'rgba(255,77,77,0.18)' }[kind];
  const fg = kind === 'primary' || kind === 'amber' ? C.primaryText : kind === 'danger' ? C.red : C.text;
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      disabled={busy || disabled}
      style={({ pressed }) => [s.btn, { backgroundColor: bg, opacity: disabled ? 0.4 : pressed ? 0.75 : 1 }]}>
      {busy ? <ActivityIndicator color={fg} /> : <Text style={[s.btnText, { color: fg }]}>{title}</Text>}
    </Pressable>
  );
}

export function Row({ title, detail, onPress, right, last, tone }: {
  title: string; detail?: string; onPress?: () => void; right?: ReactNode; last?: boolean; tone?: 'danger';
}) {
  return (
    <Pressable onPress={onPress} disabled={!onPress} style={({ pressed }) => [s.row, !last && s.rowLine, pressed && { opacity: 0.6 }]}>
      <Text style={[s.rowTitle, tone === 'danger' && { color: C.red }]} numberOfLines={2}>{title}</Text>
      {right ?? (detail != null || onPress ? <Text style={s.rowDetail} numberOfLines={1}>{detail ?? ''}{onPress ? '  ›' : ''}</Text> : null)}
    </Pressable>
  );
}

export function Toggle({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return <Switch value={value} onValueChange={onChange} trackColor={{ true: C.cyan, false: C.card2 }} thumbColor="#fff" />;
}

export function Page({ title, onBack, children, tone }: { title: string; onBack?: () => void; children: ReactNode; tone?: keyof typeof AMBIENT }) {
  const inset = useSafeAreaInsets();
  return (
    <Ambient tone={tone}>
      <ScrollView contentContainerStyle={{ paddingTop: inset.top + 8, paddingBottom: inset.bottom + 110, paddingHorizontal: 16, gap: 14 }}>
        {onBack && (
          <Pressable onPress={onBack} hitSlop={12} accessibilityRole="button">
            <Text style={{ color: C.cyan, fontSize: 16 }}>‹ 返回</Text>
          </Pressable>
        )}
        <Text style={s.h1}>{title}</Text>
        {children}
      </ScrollView>
    </Ambient>
  );
}

export function Hint({ children }: { children: ReactNode }) {
  return <Text style={s.hint}>{children}</Text>;
}

export function Empty({ text }: { text: string }) {
  return <Text style={[s.hint, { textAlign: 'center', paddingVertical: 24 }]}>{text}</Text>;
}

export const s = StyleSheet.create({
  glass: { borderRadius: 22, overflow: 'hidden', zIndex: 0, backgroundColor: C.card, borderWidth: StyleSheet.hairlineWidth, borderColor: 'rgba(255,255,255,0.16)' },
  btn: { height: 52, borderRadius: 26, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 20 },
  btnText: { fontSize: 16, fontWeight: '600' },
  row: { minHeight: 52, paddingHorizontal: 16, paddingVertical: 12, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  rowLine: { borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: C.line },
  rowTitle: { color: C.text, fontSize: 16, flexShrink: 1 },
  rowDetail: { color: C.sub, fontSize: 15, flexShrink: 0, maxWidth: '55%' },
  h1: { color: C.text, fontSize: 32, fontWeight: '700', marginTop: 4 },
  hint: { color: C.sub, fontSize: 13, lineHeight: 19, paddingHorizontal: 4 },
  label: { color: C.sub, fontSize: 12 },
  big: { color: C.text, fontSize: 26, fontWeight: '600', fontVariant: ['tabular-nums'] },
});
