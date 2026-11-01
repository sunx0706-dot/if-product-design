"""邮箱：接主人自己的邮箱（IMAP：QQ 邮箱、163、Gmail、iCloud、Outlook…），伊芙能说「有几封新邮件、谁发的、写了什么」。

主人在 App 里填：IMAP 服务器（QQ 是 imap.qq.com，163 是 imap.163.com）、邮箱、「授权码」（不是登录密码；
在邮箱网页版的设置里开 IMAP 时给的）。只读：看的时候不标成已读，也不删、不发。
"""
import email
import imaplib

from . import netguard
from email.header import decode_header, make_header
from email.utils import parseaddr

IMAP = imaplib.IMAP4_SSL        # 测试时换成假的


class MailError(Exception):
    pass


def _h(v):
    try:
        return str(make_header(decode_header(v or '')))
    except Exception:
        return v or ''


def _body(msg):
    parts = msg.walk() if msg.is_multipart() else [msg]
    html = ''
    for p in parts:
        ctype = p.get_content_type()
        if p.get_filename() or ctype not in ('text/plain', 'text/html'):
            continue
        raw = p.get_payload(decode=True) or b''
        text = raw.decode(p.get_content_charset() or 'utf-8', errors='replace')
        if ctype == 'text/plain':
            return text
        html = html or text
    import re
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))      # 只有网页格式的：去掉标签


class Mailbox:
    def __init__(self, host, username, password, port=993):
        try:
            netguard.check_host(host, int(port))
        except netguard.Blocked as e:
            raise MailError(str(e))
        try:
            self.m = IMAP(host, int(port))
            self.m.login(username, password)
        except (OSError, imaplib.IMAP4.error) as e:
            msg = str(e)
            if 'auth' in msg.lower() or 'login' in msg.lower() or 'password' in msg.lower():
                raise MailError('邮箱登录不上：要用邮箱设置里开 IMAP 时给的授权码，不是登录密码')
            raise MailError('连不上邮箱服务器：看看 IMAP 地址对不对')
        self.m.select('INBOX', readonly=True)                 # 只读：伊芙看了不会变成已读

    def unread(self, limit=10):
        """没读的邮件，新的在前：[{id, from, subject, date}]"""
        typ, data = self.m.search(None, 'UNSEEN')
        ids = (data[0] or b'').split()[-limit:][::-1]
        out = []
        for i in ids:
            typ, d = self.m.fetch(i, '(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])')
            h = email.message_from_bytes(d[0][1])
            name, addr = parseaddr(_h(h.get('From')))
            out.append({'id': i.decode(), 'from': name or addr, 'subject': _h(h.get('Subject')) or '（没有标题）', 'date': h.get('Date', '')})
        return out

    def read(self, mid, max_chars=2000):
        if not str(mid).isdigit():                    # 只能是一封信的编号，不能是「1:*」这种一下拿一堆
            raise MailError('没有这封邮件')
        typ, d = self.m.fetch(str(mid).encode(), '(BODY.PEEK[])')
        if not d or not isinstance(d[0], tuple):
            raise MailError('没有这封邮件')
        msg = email.message_from_bytes(d[0][1])
        name, addr = parseaddr(_h(msg.get('From')))
        return {'from': name or addr, 'subject': _h(msg.get('Subject')), 'text': _body(msg).strip()[:max_chars]}

    def close(self):
        try:
            self.m.logout()
        except Exception:
            pass
