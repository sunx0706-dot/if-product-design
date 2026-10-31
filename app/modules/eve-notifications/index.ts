// 安卓读通知转给伊芙（原生部分在 android/）。iPhone、网页、Expo Go 里没有这个模块：都返回「不支持」
import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo';

type Native = {
  hasAccess(): boolean;
  openAccessSettings(): void;
  configure(base: string | null, uid: string | null, token: string | null, on: boolean): void;
  isOn(): boolean;
};

const native = Platform.OS === 'android' ? requireOptionalNativeModule<Native>('EveNotifications') : null;

export const supported = !!native;
export const hasAccess = () => native?.hasAccess() ?? false;
export const isOn = () => native?.isOn() ?? false;
export const openAccessSettings = () => native?.openAccessSettings();
export function setForwarding(on: boolean, s?: { base: string; uid: string; token: string }) {
  native?.configure(on && s ? s.base : null, on && s ? s.uid : null, on && s ? s.token : null, on && !!s);
}
