"""主人能接的外部服务，以及接上之前的检查（地址、密码对不对，能不能连上）。"""
from . import calendar_sync, homeassistant, mail


class IntegrationError(Exception):
    pass


def _check_ha(body):
    url, token = (body.get('url') or '').strip(), (body.get('token') or '').strip()
    if not url.startswith(('http://', 'https://')) or not token:
        raise IntegrationError('要填 Home Assistant 的地址（https://…）和长期访问令牌')
    try:
        homeassistant.HomeAssistant(url, token).check()
    except homeassistant.HAError as e:
        raise IntegrationError(str(e))
    return {'url': url, 'token': token}


def _check_caldav(body):
    cfg = {k: (body.get(k) or '').strip() for k in ('url', 'username', 'password')}
    if not cfg['url'].startswith('https://') or not cfg['username'] or not cfg['password']:
        raise IntegrationError('要填日历服务器地址（iCloud：https://caldav.icloud.com）、账号和 App 专用密码')
    try:
        cfg['calendar'] = calendar_sync.CalDAV(cfg['url'], cfg['username'], cfg['password']).find_calendar()   # 找到用哪个日历，记下来
    except calendar_sync.CalError as e:
        raise IntegrationError(str(e))
    return cfg


def _check_imap(body):
    cfg = {k: (str(body.get(k) or '')).strip() for k in ('host', 'username', 'password')}
    cfg['port'] = int(body.get('port') or 993)
    if not cfg['host'] or not cfg['username'] or not cfg['password']:
        raise IntegrationError('要填 IMAP 服务器（QQ：imap.qq.com，163：imap.163.com）、邮箱和授权码')
    try:
        mail.Mailbox(cfg['host'], cfg['username'], cfg['password'], cfg['port']).close()
    except mail.MailError as e:
        raise IntegrationError(str(e))
    return cfg


KINDS = {'home_assistant': _check_ha, 'caldav': _check_caldav, 'imap': _check_imap}


def check(kind, body):
    return KINDS[kind](body)
