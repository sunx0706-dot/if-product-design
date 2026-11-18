"""家里此刻的情况：有没有客人在、主人的手机在不在家。伊芙按这个掌握说话的分寸（学 Apple HomeView：手机在旁边才说个人的事）。

  - 有客人在：最近 10 分钟听到过认不出的声音（只有录过声纹才认得出谁是客人）。
    这时消息、邮件只说谁发来的、几条，不念内容；主人明确说「念吧」「没关系」才念。
  - 主人的手机在家：手机 App 最近 30 分钟报的定位离「家」（place_set 记的「家」）300 米以内。
    声音像主人但差一点点才到门槛时，手机在家就算主人（像 HomeView 靠旁边的 iPhone 确认是你）。
"""
import math
import time

GUEST_WINDOW = 600            # 10 分钟内听到过陌生的声音 = 客人还在
PHONE_FRESH = 1800            # 手机定位 30 分钟内的才算数
HOME_RADIUS_M = 300
HOME_NAMES = ('家', '家里', '我家', 'home')


def guest_heard(store, uid):
    store.set_kv(uid, 'guest_heard_at', time.time())


def guests_around(store, uid):
    if not store.voiceprints(uid):
        return False                                   # 没录过声纹：分不出谁是客人
    t = store.kv(uid, 'guest_heard_at')
    return bool(t) and time.time() - t < GUEST_WINDOW


def _meters(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a['lat'], a['lon'], b['lat'], b['lon']))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def phone_home(store, uid):
    """True = 手机在家；False = 手机明确在外面；None = 不知道（没开定位、没记「家」、定位太旧）"""
    here = store.kv(uid, 'location')
    places = store.kv(uid, 'places', {}) or {}
    home = next((places[n] for n in HOME_NAMES if n in places), None)
    if not here or not home or time.time() - here.get('at', 0) > PHONE_FRESH:
        return None
    return _meters(here, home) <= HOME_RADIUS_M


def summary(store, uid):
    """给模型看的一句话（没什么要注意的就返回空）"""
    notes = []
    if guests_around(store, uid):
        notes.append('家里有客人（刚听到过认不出的声音）：别主动说主人的消息内容、邮件、日程细节、待确认的金额，'
                     '只说「有几条消息」「等会儿再说」；主人明确说「念吧」「没关系」才说')
    ph = phone_home(store, uid)
    if ph is False:
        notes.append('主人的手机现在不在家')
    return '；'.join(notes)
