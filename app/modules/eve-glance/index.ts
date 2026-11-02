// 桌面小组件 + 灵动岛（iPhone）/ 进行中的通知（安卓）。原生部分：ios/、android/，iPhone 小组件本身在 app/targets/widget/。
// 网页、Expo Go 里没有这个模块：什么都不做。
import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo';

export type ActivityState = { kind: 'confirm' | 'timer' | 'nav' | 'music'; title: string; detail: string; endsAt?: number | null; face: string };

type Native = {
  setGlance(json: string): void;
  activitiesSupported(): boolean;
  startActivity(id: string, state: ActivityState): Promise<void>;
  endActivity(id: string): Promise<void>;
  activeIds(): string[];
};

const native = Platform.OS === 'web' ? null : requireOptionalNativeModule<Native>('EveGlance');

export const supported = !!native;
export const setGlance = (g: object) => native?.setGlance(JSON.stringify(g));
export const activitiesSupported = () => native?.activitiesSupported() ?? false;
export const startActivity = (id: string, s: ActivityState) => native?.startActivity(id, s) ?? Promise.resolve();
export const endActivity = (id: string) => native?.endActivity(id) ?? Promise.resolve();
export const activeIds = () => native?.activeIds() ?? [];
