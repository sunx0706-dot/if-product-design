// 设置：只放手机才能管的（权限、设备、登录）。别的设置跟伊芙说就行
import { useEffect, useState } from 'react';
import { AppState, Text } from 'react-native';

import * as Forward from '../../modules/eve-notifications';
import type { Session } from '../session';

import type { Status } from '../api';
import { backgroundLocationOn, setBackgroundLocation } from '../background';
import { C, yuan } from '../theme';
import { Glass, Hint, Page, Row, Toggle } from '../ui';

export type Sub = 'diary' | 'actions' | 'memories' | 'devices' | 'phones' | 'voices' | 'emergency' | 'home_assistant' | 'caldav' | 'imap';

export default function Settings({ status, open, logout, session }: {
  status: Status | null; open: (p: Sub) => void; logout: () => void; session: Session;
}) {
  const [loc, setLoc] = useState(false);
  const [fwd, setFwd] = useState(Forward.isOn() && Forward.hasAccess());
  const [fwdMsg, setFwdMsg] = useState('');
  // 从系统设置回来时再看一眼：主人可能刚打开了「通知使用权」
  useEffect(() => {
    const sub = AppState.addEventListener('change', (st) => {
      if (st !== 'active' || !Forward.supported) return;
      if (Forward.isOn() && Forward.hasAccess()) { setFwd(true); setFwdMsg(''); }
    });
    return () => sub.remove();
  }, []);

  function toggleFwd(v: boolean) {
    setFwdMsg('');
    Forward.setForwarding(v, session);
    if (v && !Forward.hasAccess()) {
      setFwdMsg('在打开的列表里找到「伊芙」，打开开关，再回来。');
      Forward.openAccessSettings();
      return;
    }
    setFwd(v);
  }
  const [msg, setMsg] = useState('');
  const [sure, setSure] = useState(false);
  useEffect(() => { backgroundLocationOn().then(setLoc); }, []);

  async function toggleLoc(v: boolean) {
    setMsg('');
    const err = await setBackgroundLocation(v);
    if (err) setMsg(err);
    setLoc(await backgroundLocationOn());
  }

  return (
    <Page title="设置">
      <Glass>
        <Row title="伊芙（球）" detail={status ? (status.sphere.online ? '在线' : '不在线') : '…'} />
        <Row title="挂坠" detail={status?.pendant.battery != null ? `${status.pendant.battery}%${status.pendant.docked ? ' · 充电中' : ''}` : '还没连上'} />
        <Row title="设备钥匙" onPress={() => open('devices')} last />
      </Glass>

      <Glass>
        <Row title="智能家居（Home Assistant）" onPress={() => open('home_assistant')} />
        <Row title="日历" onPress={() => open('caldav')} />
        <Row title="邮箱" onPress={() => open('imap')} last />
      </Glass>
      <Hint>接上以后，「开客厅灯」「明天有什么安排」「有新邮件吗」就是你真实的设备、日历和邮件。</Hint>

      <Glass>
        <Row title="用手机的定位" right={<Toggle value={loc} onChange={toggleLoc} />} />
        <Row title="紧急联系人" detail="挂坠长按 10 秒报警" onPress={() => open('emergency')} last />
      </Glass>
      <Hint>步行导航、「到公司提醒我」、紧急求助要用定位。只发给你自己的伊芙，不给别人。</Hint>
      {msg ? <Text style={{ color: C.pink, paddingHorizontal: 4 }}>{msg}</Text> : null}

      {Forward.supported ? (
        <>
          <Glass>
            <Row title="把微信、短信、来电告诉伊芙" right={<Toggle value={fwd} onChange={toggleFwd} />} last />
          </Glass>
          <Hint>你问「谁找我」时伊芙就知道。只转微信、QQ、短信、电话这几样的通知，只转给你自己的伊芙。</Hint>
          {fwdMsg ? <Text style={{ color: C.amber, paddingHorizontal: 4 }}>{fwdMsg}</Text> : null}
        </>
      ) : null}

      <Glass>
        <Row title="相册 · 日记" onPress={() => open('diary')} />
        <Row title="她做过的事" onPress={() => open('actions')} />
        <Row title="她记得的事" onPress={() => open('memories')} />
        <Row title="声纹" onPress={() => open('voices')} />
        <Row title="每月上限" detail={status?.monthly_cap_fen ? yuan(status.monthly_cap_fen) : '不限'} last />
      </Glass>

      <Glass>
        <Row title="已登录的手机" onPress={() => open('phones')} />
        {sure ? (
          <>
            <Row title="确定退出？要重新配对才能再登录" />
            <Row title="退出" tone="danger" onPress={logout} />
            <Row title="算了" onPress={() => setSure(false)} last />
          </>
        ) : (
          <Row title="退出登录" tone="danger" onPress={() => setSure(true)} last />
        )}
      </Glass>
      <Hint>声音、叫醒、说话习惯这些，跟伊芙当面说就能改。</Hint>
    </Page>
  );
}
