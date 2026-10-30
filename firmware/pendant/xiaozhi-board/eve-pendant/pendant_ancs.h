// iPhone 的通知（ANCS：苹果给手表、手环用的标准蓝牙通道，不用装 App）：
//   挂坠用低功耗蓝牙广播自己；iPhone「设置 → 蓝牙」里连一次、点「允许通知」，之后自动重连。
//   来一条通知 → 回调（App、发件人、内容）→ 挂坠闪灯震一下，并转给伊芙大脑（POST /inbox），主人问「谁找我」时大脑就知道。
//   蓝牙连着 / 断开也报给行为逻辑：戴着挂坠走动时手机断开 20 秒 = 手机可能落下了。
// 安卓手机没有 ANCS，通知由手机 App 转（以后做）。
#ifndef EVE_PENDANT_ANCS_H
#define EVE_PENDANT_ANCS_H

#include <functional>
#include <string>

class PendantAncs {
public:
    using NotifyFn = std::function<void(const std::string& app, const std::string& sender, const std::string& text)>;
    using LinkFn = std::function<void(bool connected)>;
    void Start(NotifyFn on_notify, LinkFn on_link);
};

#endif
