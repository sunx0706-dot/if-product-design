"""服务器直接发短信（紧急求助用）：不靠主人的手机，手机没电、没开 App 也发得出去。

两家，按部署的地区选（环境变量 EVE_SMS_PROVIDER）：
  - aliyun：阿里云短信（中国大陆）。国内短信只能按「模板」发：先在阿里云短信控制台申请签名和两个模板，审核通过后填进来：
      紧急求助模板（EVE_ALIYUN_SMS_TPL_SOS），例：「${name}刚刚在伊芙挂坠上长按报警，可能遇到危险，最后的位置：${place}。请马上联系 ta，必要时报警。」
      误报模板（EVE_ALIYUN_SMS_TPL_CANCEL），例：「刚才${name}的报警是误报，ta 没事了，别担心。」
    变量只有 name（主人的名字）、place（位置链接或「还没拿到位置」）两个。
  - twilio：Twilio（海外），短信内容不用审核，直接发。
没配就返回 False，大脑退回到「让主人的手机发」。
不用阿里云 / Twilio 的 SDK：两家的接口都直接用 HTTP 调（签名自己算），少装东西。
"""
import base64
import datetime
import hashlib
import hmac
import json
import re
import urllib.parse
import urllib.request
import uuid

CFG = {'provider': '', 'send': None}          # configure() 或测试里设；send(phone, kind, name, place) -> (ok, detail)


def valid_phone(s):
    """手机号：中国大陆 11 位（1 开头），或者带 + 的国际号码（7–15 位数字）"""
    s = re.sub(r'[\s-]', '', s or '')
    return s if re.fullmatch(r'1\d{10}', s) or re.fullmatch(r'\+\d{7,15}', s) else ''


def configure(settings, http=None):
    p = (settings.sms_provider or '').lower()
    CFG['provider'] = ''
    CFG['send'] = None
    if p == 'aliyun' and settings.aliyun_ak_id and settings.aliyun_ak_secret and settings.aliyun_sms_sign and settings.aliyun_sms_tpl_sos:
        CFG['provider'], CFG['send'] = 'aliyun', Aliyun(settings, http).send
    elif p == 'twilio' and settings.twilio_sid and settings.twilio_token and settings.twilio_from:
        CFG['provider'], CFG['send'] = 'twilio', Twilio(settings, http).send


def available():
    return CFG['send'] is not None


def send(phone, kind, name, place=''):
    """kind = sos / cancel。返回 (成没成, 说明)"""
    if not CFG['send']:
        return False, '没配短信服务'
    try:
        return CFG['send'](phone, kind, name, place)
    except Exception as e:                                   # 网不通、签名错……都不能让报警流程断掉
        return False, str(e)[:200]


def _http(req):
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read()


class Aliyun:
    """阿里云短信 SendSms（RPC 风格，签名 HMAC-SHA1）"""
    URL = 'https://dysmsapi.aliyuncs.com/'

    def __init__(self, s, http=None):
        self.id, self.secret, self.sign = s.aliyun_ak_id, s.aliyun_ak_secret, s.aliyun_sms_sign
        self.tpl = {'sos': s.aliyun_sms_tpl_sos, 'cancel': s.aliyun_sms_tpl_cancel or s.aliyun_sms_tpl_sos}
        self.http = http or _http

    @staticmethod
    def _enc(v):
        return urllib.parse.quote(str(v), safe='~')

    def signed_query(self, params):
        base = {'AccessKeyId': self.id, 'Action': 'SendSms', 'Format': 'JSON', 'RegionId': 'cn-hangzhou', 'SignatureMethod': 'HMAC-SHA1',
                'SignatureNonce': uuid.uuid4().hex, 'SignatureVersion': '1.0', 'Version': '2017-05-25',
                'Timestamp': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), **params}
        canon = '&'.join(f'{self._enc(k)}={self._enc(base[k])}' for k in sorted(base))
        to_sign = 'GET&%2F&' + self._enc(canon)
        sig = base64.b64encode(hmac.new((self.secret + '&').encode(), to_sign.encode(), hashlib.sha1).digest()).decode()
        return f'Signature={self._enc(sig)}&{canon}'

    def send(self, phone, kind, name, place):
        tp = {'name': name[:20]} if kind == 'cancel' else {'name': name[:20], 'place': place[:200] or '还没拿到位置'}
        q = self.signed_query({'PhoneNumbers': phone.lstrip('+'), 'SignName': self.sign, 'TemplateCode': self.tpl[kind],
                               'TemplateParam': json.dumps(tp, ensure_ascii=False)})
        r = json.loads(self.http(urllib.request.Request(self.URL + '?' + q)))
        return r.get('Code') == 'OK', r.get('Message', '')


class Twilio:
    def __init__(self, s, http=None):
        self.sid, self.token, self.frm = s.twilio_sid, s.twilio_token, s.twilio_from
        self.http = http or _http

    def send(self, phone, kind, name, place):
        body = (f'Eve: {name} just pressed the SOS on their pendant and may be in danger. Last location: {place or "unknown"}. '
                f'Please contact them now; call the police if needed.' if kind == 'sos' else
                f'Eve: the alert from {name} was a false alarm. They are OK.')
        data = urllib.parse.urlencode({'To': phone, 'From': self.frm, 'Body': body}).encode()
        req = urllib.request.Request(f'https://api.twilio.com/2010-04-01/Accounts/{self.sid}/Messages.json', data=data)
        req.add_header('Authorization', 'Basic ' + base64.b64encode(f'{self.sid}:{self.token}'.encode()).decode())
        r = json.loads(self.http(req))
        return r.get('status') in ('queued', 'sending', 'sent', 'accepted'), r.get('message', '') or r.get('status', '')
