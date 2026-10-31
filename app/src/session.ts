// 登录信息（大脑地址、用户编号、App 钥匙）存在系统钥匙串里；网页预览时退回到浏览器存储
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

export type Session = { base: string; uid: string; token: string };
const KEY = 'eve_session';

export async function loadSession(): Promise<Session | null> {
  try {
    const raw = Platform.OS === 'web' ? globalThis.localStorage?.getItem(KEY) : await SecureStore.getItemAsync(KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

export async function saveSession(s: Session | null) {
  const raw = s ? JSON.stringify(s) : null;
  if (Platform.OS === 'web') {
    try {
      raw ? globalThis.localStorage?.setItem(KEY, raw) : globalThis.localStorage?.removeItem(KEY);
    } catch {}
    return;
  }
  raw ? await SecureStore.setItemAsync(KEY, raw) : await SecureStore.deleteItemAsync(KEY);
}
