"""主人能接的外部服务，以及接上之前的检查（地址、密码对不对，能不能连上）。"""
from . import homeassistant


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


KINDS = {'home_assistant': _check_ha}


def check(kind, body):
    return KINDS[kind](body)
