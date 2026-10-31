// 确认要本人在手机上过一下指纹 / 面容（付款只认这两种；大脑那边也会检查）
import * as LocalAuthentication from 'expo-local-authentication';
import { Platform } from 'react-native';

export type Method = 'fingerprint' | 'face_id';

export async function verifyOwner(reason: string): Promise<{ ok: true; method: Method } | { ok: false; error: string }> {
  if (Platform.OS === 'web') return { ok: false, error: '网页预览里没有指纹 / 面容，请在手机上确认' };
  if (!(await LocalAuthentication.hasHardwareAsync()) || !(await LocalAuthentication.isEnrolledAsync()))
    return { ok: false, error: '这台手机没有设置指纹或面容：先在系统设置里录一个' };
  const types = await LocalAuthentication.supportedAuthenticationTypesAsync();
  const method: Method = types.includes(LocalAuthentication.AuthenticationType.FACIAL_RECOGNITION) ? 'face_id' : 'fingerprint';
  const r = await LocalAuthentication.authenticateAsync({ promptMessage: reason, cancelLabel: '不用了', disableDeviceFallback: true });
  return r.success ? { ok: true, method } : { ok: false, error: '没有确认' };
}
