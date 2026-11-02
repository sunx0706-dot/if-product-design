// 伊芙手机 App：只做手机才能做的事——登录、点头确认（付款要指纹 / 面容）、帮你发消息、余额、定位、管设备。
// 别的都跟伊芙说。
import Constants from 'expo-constants';
import * as Notifications from 'expo-notifications';
import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, AppState, Platform, Pressable, Text, View } from 'react-native';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';

import { api as makeApi, ApiError, type PhoneTask, type Status } from './src/api';
import * as Forward from './modules/eve-notifications';
import { syncGlance } from './src/glance';
import { notifyNewPending } from './src/background';
import Connect from './src/screens/Connect';
import Home from './src/screens/Home';
import { Actions, Devices, Emergency, Memories, Phones, Voices } from './src/screens/Lists';
import Pair from './src/screens/Pair';
import Diary from './src/screens/Diary';
import Settings, { type Sub } from './src/screens/Settings';
import Wallet from './src/screens/Wallet';
import { loadSession, saveSession, type Session } from './src/session';
import { Reveal } from './src/motion';
import { C } from './src/theme';
import { Glass } from './src/ui';

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: false }),
});

const DEFAULT_BASE: string = (Constants.expoConfig?.extra?.eveBase as string | undefined) ?? '';
const POLL_MS = 10_000;
type Tab = 'home' | 'wallet' | 'settings';

export default function App() {
  return (
    <SafeAreaProvider>
      <StatusBar style="light" />
      <Root />
    </SafeAreaProvider>
  );
}

function Root() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  useEffect(() => { loadSession().then(setSession); }, []);
  if (session === undefined)
    return <View style={{ flex: 1, backgroundColor: C.bg, justifyContent: 'center' }}><ActivityIndicator color={C.sub} /></View>;
  if (!session)
    return <Pair defaultBase={DEFAULT_BASE} onDone={async (s) => {
      await saveSession(s);
      if (Platform.OS !== 'web') Notifications.requestPermissionsAsync().catch(() => {});
      setSession(s);
    }} />;
  return <Main session={session} logout={async () => { Forward.setForwarding(false); await saveSession(null); setSession(null); }} />;
}

function Main({ session, logout }: { session: Session; logout: () => void }) {
  const api = useMemo(() => makeApi(session), [session]);
  const [tab, setTab] = useState<Tab>('home');
  const [sub, setSub] = useState<Sub | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [tasks, setTasks] = useState<PhoneTask[]>([]);
  const [offline, setOffline] = useState('');
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  // 圆形扩散转场：记住最近一次手指按下的位置，换页面时新页面从那里扩散出来；返回时旧页面缩回去
  const touch = useRef({ x: 0, y: 0 });
  const lastKey = useRef<string>('home');
  const pageKey = sub ?? tab;
  const back = !sub && lastKey.current !== tab && !['home', 'wallet', 'settings'].includes(lastKey.current);
  useEffect(() => { lastKey.current = pageKey; }, [pageKey]);

  const refresh = useCallback(async () => {
    try {
      const st = await api.status();
      setStatus(st);
      setOffline('');
      notifyNewPending(st.pending);
      const got = await api.phoneTasks();      // 大脑交出来就算「正在发」：这里记住，发完再回报
      if (got.length) setTasks((old) => [...old, ...got.filter((t) => !old.some((o) => o.id === t.id))]);
      syncGlance(st).catch(() => {});        // 桌面小组件、灵动岛
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return logout();   // 这台手机被退出了
      setOffline((e as Error).message);
    }
  }, [api, logout]);

  useEffect(() => {
    const start = () => { refresh(); timer.current = setInterval(refresh, POLL_MS); };
    const stop = () => { if (timer.current) clearInterval(timer.current); timer.current = null; };
    start();
    const sub = AppState.addEventListener('change', (st) => (st === 'active' ? (stop(), start()) : stop()));
    return () => { stop(); sub.remove(); };
  }, [refresh]);

  let page;
  if (sub === 'diary') page = <Diary api={api} onBack={() => setSub(null)} />;
  else if (sub === 'actions') page = <Actions api={api} onBack={() => setSub(null)} />;
  else if (sub === 'memories') page = <Memories api={api} onBack={() => setSub(null)} />;
  else if (sub === 'devices') page = <Devices api={api} onBack={() => setSub(null)} />;
  else if (sub === 'phones') page = <Phones api={api} onBack={() => setSub(null)} />;
  else if (sub === 'voices') page = <Voices api={api} onBack={() => setSub(null)} />;
  else if (sub === 'emergency') page = <Emergency api={api} onBack={() => setSub(null)} />;
  else if (sub === 'home_assistant' || sub === 'caldav' || sub === 'imap') page = <Connect api={api} kind={sub} onBack={() => setSub(null)} />;
  else if (tab === 'wallet') page = <Wallet api={api} onChanged={refresh} />;
  else if (tab === 'settings') page = <Settings status={status} open={setSub} logout={logout} session={session} />;
  else page = <Home api={api} status={status} tasks={tasks} refresh={refresh}
    onTaskDone={(id) => setTasks((t) => t.filter((x) => x.id !== id))} openActions={() => { setTab('settings'); setSub('actions'); }} openDiary={() => { setTab('settings'); setSub('diary'); }} />;

  return (
    <View style={{ flex: 1, backgroundColor: C.bg }} onTouchStart={(e) => { touch.current = { x: e.nativeEvent.pageX, y: e.nativeEvent.pageY }; }}>
      <Reveal pageKey={pageKey} origin={touch.current} back={back}>{page}</Reveal>
      {offline ? <Offline text={offline} /> : null}
      {!sub && <TabBar tab={tab} setTab={setTab} />}
    </View>
  );
}

function Offline({ text }: { text: string }) {
  const inset = useSafeAreaInsets();
  return (
    <View pointerEvents="none" style={{ position: 'absolute', top: inset.top + 4, left: 16, right: 16, alignItems: 'center' }}>
      <Text style={{ color: C.pink, backgroundColor: 'rgba(0,0,0,0.6)', paddingHorizontal: 12, paddingVertical: 6, borderRadius: 12, overflow: 'hidden' }}>{text}</Text>
    </View>
  );
}

function TabBar({ tab, setTab }: { tab: Tab; setTab: (t: Tab) => void }) {
  const inset = useSafeAreaInsets();
  const items: [Tab, string][] = [['home', '伊芙'], ['wallet', '充值'], ['settings', '设置']];
  return (
    <View style={{ position: 'absolute', left: 0, right: 0, bottom: inset.bottom + 12, alignItems: 'center' }}>
      <Glass style={{ flexDirection: 'row', padding: 5, borderRadius: 30 }}>
        {items.map(([k, label]) => (
          <Pressable key={k} onPress={() => setTab(k)} accessibilityRole="tab" accessibilityState={{ selected: tab === k }}
            style={{ paddingHorizontal: 22, paddingVertical: 10, borderRadius: 25, backgroundColor: tab === k ? C.card2 : 'transparent' }}>
            <Text style={{ color: tab === k ? C.text : C.sub, fontWeight: tab === k ? '700' : '500' }}>{label}</Text>
          </Pressable>
        ))}
      </Glass>
    </View>
  );
}
