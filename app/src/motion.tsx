// 交互动效：完成反馈按钮、勾选（含联动的半选）、叠卡展开、吸附滑动卡（加划线）、惯性滚轮、圆形扩散转场。
// 只用 React Native 自带的 Animated / PanResponder（不加原生库，不用重新打包）；能交给原生线程的动画都交给原生线程。
// 系统打开了「减弱动态效果」时，动画时长都变成 0。
import * as Haptics from 'expo-haptics';
import { type ReactNode, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import {
  AccessibilityInfo, ActivityIndicator, Animated, Easing, type LayoutChangeEvent, PanResponder, Platform, Pressable, StyleSheet, Text, View,
  useWindowDimensions, type ViewStyle,
} from 'react-native';

import { C } from './theme';
import { Glass } from './ui';

const ND = Platform.OS !== 'web';                       // 网页版不支持原生驱动
const buzz = {
  light: () => Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {}),
  medium: () => Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium).catch(() => {}),
  tick: () => Haptics.selectionAsync().catch(() => {}),
  ok: () => Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {}),
  bad: () => Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error).catch(() => {}),
};

let reduced = false;
AccessibilityInfo.isReduceMotionEnabled?.().then((v) => { reduced = !!v; }).catch(() => {});
AccessibilityInfo.addEventListener?.('reduceMotionChanged', (v) => { reduced = !!v; });
const ms = (t: number) => (reduced ? 0 : t);

// ---------- 1. 完成反馈按钮：按下 → 缩成圆圈转圈 → 成功变绿打勾（震一下）→ 回来；失败左右抖一下 ----------
type Kind = 'primary' | 'glass' | 'amber' | 'danger';
const BG: Record<Kind, string> = { primary: C.primary, glass: C.card2, amber: C.amber, danger: 'rgba(255,77,77,0.18)' };
const FG: Record<Kind, string> = { primary: C.primaryText, glass: C.text, amber: C.primaryText, danger: C.red };

export function DoneButton({ title, doneTitle, onPress, onDone, kind = 'primary', disabled }: {
  title: string; doneTitle?: string; kind?: Kind; disabled?: boolean;
  onPress: () => Promise<boolean | void>;                 // 返回 false = 没成（不打勾）；抛错 = 失败（抖一下）
  onDone?: () => void;                                    // 打完勾以后（比如关掉弹层）
}) {
  const [phase, setPhase] = useState<'idle' | 'busy' | 'done'>('idle');
  const [w, setW] = useState(0);
  const morph = useRef(new Animated.Value(0)).current;    // 0 = 长条，1 = 圆（宽度，JS 驱动）
  const check = useRef(new Animated.Value(0)).current;    // 勾（原生）
  const spin = useRef(new Animated.Value(0)).current;
  const shake = useRef(new Animated.Value(0)).current;
  const green = useRef(new Animated.Value(0)).current;    // 颜色（JS 驱动）
  useEffect(() => {
    if (phase !== 'busy') return;
    const loop = Animated.loop(Animated.timing(spin, { toValue: 1, duration: 800, easing: Easing.linear, useNativeDriver: ND }));
    spin.setValue(0);
    loop.start();
    return () => loop.stop();
  }, [phase, spin]);

  async function go() {
    if (phase !== 'idle') return;
    buzz.light();
    setPhase('busy');
    Animated.timing(morph, { toValue: 1, duration: ms(220), easing: Easing.out(Easing.cubic), useNativeDriver: false }).start();
    let ok = true;
    try {
      ok = (await onPress()) !== false;
    } catch {
      ok = false;
      buzz.bad();
      Animated.sequence([-1, 1, -1, 1, 0].map((v) => Animated.timing(shake, { toValue: v * 8, duration: ms(55), useNativeDriver: ND }))).start();
    }
    if (ok) {
      setPhase('done');
      buzz.ok();
      Animated.parallel([
        Animated.timing(green, { toValue: 1, duration: ms(180), useNativeDriver: false }),
        Animated.spring(check, { toValue: 1, friction: 4, tension: 160, useNativeDriver: ND }),
      ]).start();
      await new Promise((r) => setTimeout(r, ms(900)));
      onDone?.();
    }
    Animated.parallel([
      Animated.timing(morph, { toValue: 0, duration: ms(260), easing: Easing.out(Easing.cubic), useNativeDriver: false }),
      Animated.timing(green, { toValue: 0, duration: ms(260), useNativeDriver: false }),
      Animated.timing(check, { toValue: 0, duration: ms(120), useNativeDriver: ND }),
    ]).start(() => setPhase('idle'));
  }

  const width = w ? morph.interpolate({ inputRange: [0, 1], outputRange: [w, 52] }) : undefined;
  const bg = green.interpolate({ inputRange: [0, 1], outputRange: [BG[kind], C.green] });
  const rot = spin.interpolate({ inputRange: [0, 1], outputRange: ['0deg', '360deg'] });
  const label = phase === 'done' && doneTitle ? doneTitle : title;
  return (
    <View onLayout={(e: LayoutChangeEvent) => setW(e.nativeEvent.layout.width)} style={{ alignItems: 'center' }}>
      <Animated.View style={{ transform: [{ translateX: shake }] }}>
        <Pressable onPress={go} disabled={disabled || phase !== 'idle'} accessibilityRole="button" accessibilityLabel={label}
          accessibilityState={{ busy: phase === 'busy', disabled }}>
          {({ pressed }) => (
            <Animated.View style={[m.btn, { width: width ?? '100%', backgroundColor: bg, opacity: disabled ? 0.4 : pressed ? 0.8 : 1 }]}>
              {phase === 'idle' ? <Text style={[m.btnText, { color: FG[kind] }]} numberOfLines={1}>{title}</Text> : null}
              {phase === 'busy' ? (
                Platform.OS === 'web' ? <ActivityIndicator color={FG[kind]} /> :
                  <Animated.View style={[m.ring, { borderColor: FG[kind], borderTopColor: 'transparent', transform: [{ rotate: rot }] }]} />
              ) : null}
              {phase === 'done' ? (
                <Animated.View style={[m.tick, { transform: [{ rotate: '45deg' }, { scale: check }], opacity: check }]} />
              ) : null}
            </Animated.View>
          )}
        </Pressable>
      </Animated.View>
    </View>
  );
}

// ---------- 2. 勾选框：勾上时弹一下、勾画出来；mixed = 半选（一组里只勾了一部分） ----------
export function Check({ value, onChange, label }: { value: boolean | 'mixed'; onChange: (v: boolean) => void; label: string }) {
  const k = useRef(new Animated.Value(value ? 1 : 0)).current;
  const pop = useRef(new Animated.Value(1)).current;
  useEffect(() => {
    Animated.parallel([
      Animated.spring(k, { toValue: value ? 1 : 0, friction: 6, tension: 220, useNativeDriver: ND }),
      Animated.sequence([
        Animated.timing(pop, { toValue: 0.82, duration: ms(70), useNativeDriver: ND }),
        Animated.spring(pop, { toValue: 1, friction: 3, tension: 260, useNativeDriver: ND }),
      ]),
    ]).start();
  }, [value, k, pop]);
  return (
    <Pressable onPress={() => { buzz.tick(); onChange(value !== true); }} hitSlop={10} accessibilityRole="checkbox"
      accessibilityState={{ checked: value === 'mixed' ? 'mixed' : value }} accessibilityLabel={label}>
      <Animated.View style={[m.box, { transform: [{ scale: pop }] }]}>
        <Animated.View style={[StyleSheet.absoluteFill, { backgroundColor: C.cyan, borderRadius: 7, opacity: k, transform: [{ scale: k }] }]} />
        {value === 'mixed'
          ? <View style={{ width: 11, height: 2.5, borderRadius: 2, backgroundColor: C.primaryText }} />
          : <Animated.View style={[m.boxTick, { opacity: k, transform: [{ rotate: '45deg' }, { scale: k }] }]} />}
      </Animated.View>
    </Pressable>
  );
}

// 勾选联动：一组组的条目，组头的勾 = 这组全勾 / 全不勾 / 半选；最上面「全选」同理
export function useLinkedChecks<T extends { id: string }>(groups: { key: string; items: T[] }[]) {
  const [sel, setSel] = useState<Set<string>>(new Set());
  const all = useMemo(() => groups.flatMap((g) => g.items.map((i) => i.id)), [groups]);
  useEffect(() => { setSel((s) => new Set([...s].filter((id) => all.includes(id)))); }, [all]);
  const state = (ids: string[]): boolean | 'mixed' => {
    const n = ids.filter((id) => sel.has(id)).length;
    return n === 0 ? false : n === ids.length ? true : 'mixed';
  };
  const set = (ids: string[], v: boolean) => setSel((s) => { const o = new Set(s); ids.forEach((id) => (v ? o.add(id) : o.delete(id))); return o; });
  return {
    selected: sel,
    count: sel.size,
    allState: state(all),
    setAll: (v: boolean) => set(all, v),
    groupState: (key: string) => state(groups.find((g) => g.key === key)?.items.map((i) => i.id) ?? []),
    setGroup: (key: string, v: boolean) => set(groups.find((g) => g.key === key)?.items.map((i) => i.id) ?? [], v),
    itemState: (id: string) => sel.has(id),
    setItem: (id: string, v: boolean) => set([id], v),
    clear: () => setSel(new Set()),
  };
}

// ---------- 3. 叠卡：多张卡叠成一摞（后面的露一条边、往后缩），点一下展开成列表，再点「收起」叠回去 ----------
export function CardStack({ children, peek = 10, label }: { children: ReactNode[]; peek?: number; label: string }) {
  const items = children.filter(Boolean);
  const [open, setOpen] = useState(false);
  const [hs, setHs] = useState<number[]>([]);
  const t = useRef(new Animated.Value(0)).current;           // 0 = 叠着，1 = 展开（高度要 JS 驱动）
  const gap = 12;
  useEffect(() => {
    Animated.spring(t, { toValue: open ? 1 : 0, friction: 8, tension: 70, useNativeDriver: false }).start();
  }, [open, t]);
  if (items.length <= 1) return <>{items}</>;
  const ready = hs.length === items.length && hs.every((h) => h > 0);
  const tops: number[] = [];
  hs.reduce((acc, h, i) => { tops[i] = acc; return acc + h + gap; }, 0);
  const full = ready ? tops[items.length - 1] + hs[items.length - 1] : 0;
  const shown = Math.min(items.length, 3);
  const folded = ready ? hs[0] + (shown - 1) * peek : 0;
  return (
    <View>
      <Animated.View style={{ height: ready ? t.interpolate({ inputRange: [0, 1], outputRange: [folded, full] }) : undefined }}>
        {items.map((node, i) => {
          const y = ready ? t.interpolate({ inputRange: [0, 1], outputRange: [Math.min(i, shown - 1) * peek, tops[i]] }) : 0;
          const sc = t.interpolate({ inputRange: [0, 1], outputRange: [1 - Math.min(i, shown) * 0.05, 1] });
          const op = t.interpolate({ inputRange: [0, 1], outputRange: [i < shown ? 1 - i * 0.25 : 0, 1] });
          return (
            <Animated.View key={i} onLayout={(e) => { const h = e.nativeEvent.layout.height; setHs((o) => { const n = [...o]; n[i] = h; return n; }); }}
              style={{ position: ready ? 'absolute' : 'relative', left: 0, right: 0, top: 0, zIndex: items.length - i,
                       transform: [{ translateY: y }, { scale: sc }], opacity: op }}
              pointerEvents={open || i === 0 ? 'auto' : 'none'}>
              {node}
            </Animated.View>
          );
        })}
        {!open && ready ? (
          <Pressable style={[StyleSheet.absoluteFill, { zIndex: 99 }]} onPress={() => { buzz.light(); setOpen(true); }}
            accessibilityRole="button" accessibilityLabel={`${label}，一共 ${items.length} 件，点一下展开`} />
        ) : null}
      </Animated.View>
      <Pressable onPress={() => { buzz.light(); setOpen(!open); }} hitSlop={8} style={{ alignSelf: 'center', paddingTop: 8 }} accessibilityRole="button">
        <Text style={{ color: C.sub, fontSize: 13 }}>{open ? '收起' : `还有 ${items.length - 1} 件 · 展开`}</Text>
      </Pressable>
    </View>
  );
}

// ---------- 4. 吸附滑动卡：左右拖；松手时没过一半弹回去，过了一半吸到那一边。
//   往右 = 处理（打开）；往左 = 划掉：标题上画一道线、卡片收起，然后才真的执行 ----------
export function SwipeCard({ title, text, action, onRight, onLeft, rightLabel = '处理', leftLabel = '不用了', accent = C.amber }: {
  title: string; text: string; action: string; onRight: () => void; onLeft: () => Promise<void> | void;
  rightLabel?: string; leftLabel?: string; accent?: string;
}) {
  const { width } = useWindowDimensions();
  const x = useRef(new Animated.Value(0)).current;          // 拖动（原生）
  const strike = useRef(new Animated.Value(0)).current;     // 划线（JS，宽度百分比）
  const fold = useRef(new Animated.Value(1)).current;       // 收起（JS，高度）
  const [h, setH] = useState(0);
  const [gone, setGone] = useState(false);
  const crossed = useRef(0);
  const W = width - 32;
  const snap = W * 0.42;
  const pan = useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 8 && Math.abs(g.dx) > Math.abs(g.dy) * 1.5,
    onPanResponderMove: (_, g) => {
      x.setValue(g.dx);
      const c = g.dx > snap ? 1 : g.dx < -snap ? -1 : 0;
      if (c !== crossed.current) { crossed.current = c; if (c) buzz.medium(); }   // 过了吸附点震一下
    },
    onPanResponderRelease: (_, g) => {
      const dx = g.dx + g.vx * 120;                              // 甩一下也算
      crossed.current = 0;
      if (dx > snap) {
        Animated.spring(x, { toValue: W * 0.5, friction: 7, useNativeDriver: ND }).start(() => {
          onRight();
          Animated.spring(x, { toValue: 0, friction: 7, useNativeDriver: ND }).start();
        });
      } else if (dx < -snap) {
        Animated.spring(x, { toValue: -W * 0.16, friction: 7, useNativeDriver: ND }).start(async () => {
          Animated.timing(strike, { toValue: 1, duration: ms(260), easing: Easing.out(Easing.quad), useNativeDriver: false }).start();
          await new Promise((r) => setTimeout(r, ms(380)));
          Animated.parallel([
            Animated.timing(x, { toValue: -W, duration: ms(220), easing: Easing.in(Easing.quad), useNativeDriver: ND }),
            Animated.timing(fold, { toValue: 0, duration: ms(260), easing: Easing.inOut(Easing.quad), useNativeDriver: false }),
          ]).start(async () => {
            setGone(true);
            await onLeft();
          });
        });
      } else {
        Animated.spring(x, { toValue: 0, friction: 6, tension: 120, useNativeDriver: ND }).start();
      }
    },
    onPanResponderTerminate: () => Animated.spring(x, { toValue: 0, useNativeDriver: ND }).start(),
  }), [W, snap, x, strike, fold, onLeft, onRight]);
  if (gone) return null;
  const rightOp = x.interpolate({ inputRange: [0, snap * 0.4, snap], outputRange: [0, 0.6, 1], extrapolate: 'clamp' });
  const leftOp = x.interpolate({ inputRange: [-snap, -snap * 0.4, 0], outputRange: [1, 0.6, 0], extrapolate: 'clamp' });
  return (
    <Animated.View style={{ height: h ? fold.interpolate({ inputRange: [0, 1], outputRange: [0, h] }) : undefined, overflow: 'hidden' }}
      accessibilityActions={[{ name: 'activate', label: rightLabel }, { name: 'decrement', label: leftLabel }]}
      onAccessibilityAction={(e) => (e.nativeEvent.actionName === 'activate' ? onRight() : onLeft())}>
      <View style={[StyleSheet.absoluteFill, m.under]}>
        <Animated.Text style={[m.underText, { color: accent, opacity: rightOp }]}>› {rightLabel}</Animated.Text>
        <Animated.Text style={[m.underText, { color: C.red, opacity: leftOp }]}>{leftLabel} ‹</Animated.Text>
      </View>
      <Animated.View {...pan.panHandlers} onLayout={(e) => { if (!h) setH(e.nativeEvent.layout.height); }} style={{ transform: [{ translateX: x }] }}>
        <Pressable onPress={onRight} accessibilityRole="button" accessibilityHint={`往右滑也是${rightLabel}，往左滑是${leftLabel}`}>
          <Glass style={{ flexDirection: 'row', alignItems: 'center', padding: 14, gap: 12, borderColor: accent + '8C' }}>
            <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: accent }} />
            <View style={{ flex: 1 }}>
              <View style={{ alignSelf: 'flex-start' }}>
                <Text style={{ color: C.text, fontWeight: '600', fontSize: 15 }}>{title}</Text>
                <Animated.View style={[m.strike, { width: strike.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }]} />
              </View>
              <View style={{ alignSelf: 'flex-start' }}>
                <Text style={{ color: C.sub, fontSize: 13 }} numberOfLines={2}>{text}</Text>
                <Animated.View style={[m.strike, { height: 1.5, opacity: 0.8, width: strike.interpolate({ inputRange: [0, 1], outputRange: ['0%', '100%'] }) }]} />
              </View>
            </View>
            <View style={{ backgroundColor: accent, borderRadius: 14, paddingHorizontal: 14, paddingVertical: 6 }}>
              <Text style={{ color: C.primaryText, fontWeight: '700' }}>{action}</Text>
            </View>
          </Glass>
        </Pressable>
      </Animated.View>
    </Animated.View>
  );
}

// ---------- 5. 惯性滚轮：甩一下顺着惯性滚，停的时候吸到某一格；越靠边越小、越淡、往后倒；每过一格轻轻震一下 ----------
export function Wheel<T>({ values, value, onChange, format, itemH = 44, rows = 5 }: {
  values: T[]; value: T; onChange: (v: T) => void; format: (v: T) => string; itemH?: number; rows?: number;
}) {
  const y = useRef(new Animated.Value(0)).current;
  const ref = useRef<ScrollViewRef>(null);
  const last = useRef(values.indexOf(value));
  const pad = itemH * Math.floor(rows / 2);
  useEffect(() => {
    const i = Math.max(0, values.indexOf(value));
    setTimeout(() => ref.current?.scrollTo({ y: i * itemH, animated: false }), 0);
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const settle = (off: number) => {
    const i = Math.max(0, Math.min(values.length - 1, Math.round(off / itemH)));
    if (Platform.OS === 'web') ref.current?.scrollTo({ y: i * itemH, animated: true });   // 网页没有原生吸附：自己吸
    if (values[i] !== value) onChange(values[i]);
  };
  return (
    <View style={{ height: itemH * rows }} accessibilityRole="adjustable" accessibilityLabel={format(value)}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={(e) => {
        const i = values.indexOf(value) + (e.nativeEvent.actionName === 'increment' ? 1 : -1);
        if (i >= 0 && i < values.length) { onChange(values[i]); ref.current?.scrollTo({ y: i * itemH, animated: true }); }
      }}>
      <View pointerEvents="none" style={[m.band, { top: pad, height: itemH }]} />
      <Animated.ScrollView
        ref={ref as never}
        showsVerticalScrollIndicator={false}
        snapToInterval={itemH}
        decelerationRate="normal"
        contentContainerStyle={{ paddingVertical: pad }}
        scrollEventThrottle={16}
        onScroll={Animated.event([{ nativeEvent: { contentOffset: { y } } }], {
          useNativeDriver: ND,
          listener: (e: { nativeEvent: { contentOffset: { y: number } } }) => {
            const i = Math.round(e.nativeEvent.contentOffset.y / itemH);
            if (i !== last.current && i >= 0 && i < values.length) { last.current = i; buzz.tick(); }
          },
        })}
        onMomentumScrollEnd={(e) => settle(e.nativeEvent.contentOffset.y)}
        onScrollEndDrag={(e) => { if (Platform.OS === 'web') settle(e.nativeEvent.contentOffset.y); }}>
        {values.map((v, i) => {
          const d = Animated.subtract(y, i * itemH);
          const r = [-itemH * 2, -itemH, 0, itemH, itemH * 2];
          return (
            <Animated.View key={i} style={{
              height: itemH, alignItems: 'center', justifyContent: 'center',
              opacity: d.interpolate({ inputRange: r, outputRange: [0.25, 0.55, 1, 0.55, 0.25], extrapolate: 'clamp' }),
              transform: [
                { perspective: 600 },
                { rotateX: d.interpolate({ inputRange: r, outputRange: ['50deg', '25deg', '0deg', '-25deg', '-50deg'], extrapolate: 'clamp' }) },
                { scale: d.interpolate({ inputRange: r, outputRange: [0.8, 0.9, 1.08, 0.9, 0.8], extrapolate: 'clamp' }) },
              ],
            }}>
              <Text style={{ color: C.text, fontSize: 22, fontWeight: '600', fontVariant: ['tabular-nums'] }}>{format(v)}</Text>
            </Animated.View>
          );
        })}
      </Animated.ScrollView>
    </View>
  );
}
type ScrollViewRef = { scrollTo: (o: { y: number; animated?: boolean }) => void };

// ---------- 6. 圆形扩散转场：新页面从手指按下的地方画一个圆扩散开；返回时旧页面缩回到按的地方 ----------
// 用法：<Reveal pageKey={key} origin={最近一次按下的位置} back={是不是返回}>{page}</Reveal>
export function Reveal({ pageKey, origin, back, children }: { pageKey: string; origin: { x: number; y: number }; back: boolean; children: ReactNode }) {
  const { width: W, height: H } = useWindowDimensions();
  const keyRef = useRef(pageKey);
  const nodeRef = useRef<ReactNode>(children);
  const [prev, setPrev] = useState<{ node: ReactNode; back: boolean; o: { x: number; y: number } } | null>(null);
  const s = useRef(new Animated.Value(1)).current;
  useLayoutEffect(() => {                                    // 画到屏幕之前就换好，不闪
    if (keyRef.current !== pageKey) {
      keyRef.current = pageKey;
      setPrev({ node: nodeRef.current, back, o: { ...origin } });
      s.setValue(back ? 1 : 0.001);
      Animated.timing(s, { toValue: back ? 0.001 : 1, duration: ms(back ? 340 : 420), easing: back ? Easing.in(Easing.cubic) : Easing.out(Easing.cubic), useNativeDriver: ND })
        .start(() => setPrev(null));
    }
    nodeRef.current = children;
  });
  if (!prev) return <View style={{ flex: 1 }}>{children}</View>;
  const { x, y } = prev.o;
  const R = Math.max(1, Math.hypot(Math.max(x, W - x), Math.max(y, H - y)));
  const inv = Animated.divide(1, s);
  const dx = x - W / 2, dy = y - H / 2;
  const under = prev.back ? children : prev.node;            // 底下整页显示的
  const over = prev.back ? prev.node : children;             // 在圆里面的
  return (
    <View style={{ flex: 1 }}>
      <View style={StyleSheet.absoluteFill} pointerEvents="none">{under}</View>
      <Animated.View pointerEvents="none" style={{ position: 'absolute', left: x - R, top: y - R, width: 2 * R, height: 2 * R, borderRadius: R, overflow: 'hidden', transform: [{ scale: s }] }}>
        <Animated.View style={{ position: 'absolute', left: R - x, top: R - y, width: W, height: H,
          transform: [{ translateX: dx }, { translateY: dy }, { scale: inv }, { translateX: -dx }, { translateY: -dy }] }}>
          {over}
        </Animated.View>
      </Animated.View>
    </View>
  );
}

const m = StyleSheet.create({
  btn: { height: 52, borderRadius: 26, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 20, overflow: 'hidden' },
  btnText: { fontSize: 16, fontWeight: '600' },
  ring: { width: 22, height: 22, borderRadius: 11, borderWidth: 2.5 },
  tick: { width: 11, height: 20, borderRightWidth: 3.5, borderBottomWidth: 3.5, borderColor: '#fff', marginTop: -4 },
  box: { width: 24, height: 24, borderRadius: 7, borderWidth: 1.5, borderColor: 'rgba(255,255,255,0.45)', alignItems: 'center', justifyContent: 'center' },
  boxTick: { width: 7, height: 12, borderRightWidth: 2.5, borderBottomWidth: 2.5, borderColor: C.primaryText, marginTop: -2 },
  under: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingHorizontal: 18, borderRadius: 22, backgroundColor: 'rgba(255,255,255,0.05)' },
  underText: { fontSize: 15, fontWeight: '700' },
  strike: { position: 'absolute', left: 0, top: '52%', height: 2, borderRadius: 1, backgroundColor: C.red },
  band: { position: 'absolute', left: 0, right: 0, borderRadius: 12, backgroundColor: 'rgba(255,255,255,0.08)', borderWidth: StyleSheet.hairlineWidth, borderColor: 'rgba(255,255,255,0.18)' },
});

export type { ViewStyle };
