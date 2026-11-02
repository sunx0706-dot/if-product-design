// 在后台做的两件事（App 关着也照做）：
// 1. 把手机定位交给大脑：步行导航、地点提醒（到公司 / 离开家）、紧急求助（挂坠长按 10 秒报警时发位置）都靠它；
// 2. 顺便看一眼有没有新的「等你确认」，有就发一条手机通知，点开直接处理。
import * as Location from 'expo-location';
import * as Notifications from 'expo-notifications';
import * as TaskManager from 'expo-task-manager';
import { Platform } from 'react-native';

import { api } from './api';
import { syncGlance } from './glance';
import { loadSession } from './session';

export const LOCATION_TASK = 'eve-location';
const seen = new Set<string>();

export async function notifyNewPending(items: { id: string; kind: string; summary: string }[]) {
  for (const p of items) {
    if (seen.has(p.id)) continue;
    seen.add(p.id);
    await Notifications.scheduleNotificationAsync({
      content: { title: p.kind === 'payment' ? '伊芙：等你付款确认' : '伊芙：等你确认', body: p.summary, data: { pending: p.id } },
      trigger: null,
    }).catch(() => {});
  }
}

if (Platform.OS !== 'web') {
  TaskManager.defineTask<{ locations: Location.LocationObject[] }>(LOCATION_TASK, async ({ data, error }) => {
    if (error || !data?.locations?.length) return;
    const s = await loadSession();
    if (!s) return;
    const last = data.locations[data.locations.length - 1];
    const a = api(s);
    try {
      await a.location(last.coords.latitude, last.coords.longitude);
      const st = await a.status();
      await notifyNewPending(st.pending);
      await syncGlance(st);                       // App 关着时也更新小组件、灵动岛
    } catch {
      // 没网就等下一次
    }
  });
}

// 打开 / 关掉后台定位。要两层授权：先「使用 App 时」，再「始终」（iPhone 会分两次问）
export async function setBackgroundLocation(on: boolean): Promise<string | null> {
  if (Platform.OS === 'web') return '网页预览里没有定位';
  const started = await Location.hasStartedLocationUpdatesAsync(LOCATION_TASK).catch(() => false);
  if (!on) {
    if (started) await Location.stopLocationUpdatesAsync(LOCATION_TASK);
    return null;
  }
  if ((await Location.requestForegroundPermissionsAsync()).status !== 'granted') return '没有定位权限：在系统设置里给伊芙打开';
  if ((await Location.requestBackgroundPermissionsAsync()).status !== 'granted') return '要选「始终允许」，App 关着时才能提醒你';
  if (!started) {
    await Location.startLocationUpdatesAsync(LOCATION_TASK, {
      accuracy: Location.Accuracy.Balanced,
      distanceInterval: 50, // 走 50 米报一次，省电
      deferredUpdatesInterval: 60_000,
      pausesUpdatesAutomatically: true,
      activityType: Location.ActivityType.Fitness,
      showsBackgroundLocationIndicator: false,
      foregroundService: { notificationTitle: '伊芙在帮你看着路', notificationBody: '导航、到地方提醒、紧急求助要用定位' },
    });
  }
  return null;
}

export async function backgroundLocationOn() {
  if (Platform.OS === 'web') return false;
  return Location.hasStartedLocationUpdatesAsync(LOCATION_TASK).catch(() => false);
}
