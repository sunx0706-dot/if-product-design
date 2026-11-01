"""主人填的外部地址（Home Assistant、日历、邮箱）只准连外网。

不然有人填一个服务器内网的地址（127.0.0.1、10.x、云服务器的 169.254.169.254 元数据地址……），
就能借大脑去探内网、拿云上的密钥（叫 SSRF）。每次连之前、包括跳转以后，都查一下要连的地址。
大脑和 Home Assistant 在同一个内网、确实要连内网地址时，设 EVE_ALLOW_PRIVATE_INTEGRATIONS=1。
"""
import ipaddress
import os
import socket
from urllib.parse import urlsplit


class Blocked(Exception):
    pass


def check_host(host, port=443):
    if os.environ.get('EVE_ALLOW_PRIVATE_INTEGRATIONS') == '1':
        return
    if not host:
        raise Blocked('地址不对')
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise Blocked(f'找不到 {host} 这个地址')
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise Blocked('这个地址是内网地址，大脑在云上连不到（Home Assistant 要用外网能打开的远程地址）')


def check_url(url):
    u = urlsplit(str(url))
    if u.scheme not in ('http', 'https'):
        raise Blocked('地址要以 https:// 开头')
    check_host(u.hostname, u.port or (443 if u.scheme == 'https' else 80))


def httpx_hook(request):
    """给 httpx 用：每个请求（包括跳转后的）发出去之前都查一次"""
    check_url(request.url)
