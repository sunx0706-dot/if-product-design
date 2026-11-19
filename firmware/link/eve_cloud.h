// 球和挂坠直接找伊芙大脑（不经过小智服务端）：
//   - 大脑地址、密码、用户编号：小智服务端的 eve_device 插件第一次对话时交过来（MCP 工具 self.eve.link），存进 NVS；
//   - 取命令：GET /v1/users/{用户}/device_cmds?target=sphere|pendant&wait=25（闹钟、导航提示这些，主人在哪说的都能送到）。
//     Listen() 开一个任务一直挂着这个请求：大脑有命令马上回，没有就 25 秒后回空的、再挂上，所以命令几乎是立刻到；
//   - 挂坠把 iPhone 的通知转给大脑：POST /v1/users/{用户}/inbox。
// 网络用小智自己的 Http（新版：Board::GetInstance().GetNetwork()->CreateHttp(0)；老版本是 Board::GetInstance().CreateHttp()，装的时候核对）。
#ifndef EVE_CLOUD_H
#define EVE_CLOUD_H

#include <deque>
#include <mutex>
#include <string>
#include <vector>

class EveCloud {
public:
    void Load();                                                    // 开机读 NVS
    std::string Link(const std::string& json);                      // self.eve.link：{"url","token","user"}
    bool Linked() const { return !url_.empty() && !user_.empty(); }
    std::vector<std::string> TakeCmds(const char* target, int wait_s = 0);   // 每条命令一个 JSON 字符串；网络不通返回空
    void Listen(const char* target);                                // 开一个任务一直等大脑的命令（收到的放进队列）
    std::vector<std::string> PopCmds();                             // 主循环里取走队列里的命令去执行
    bool PostInbox(const std::string& app, const std::string& sender, const std::string& text);
    bool PostPendantState(bool docked, bool earphone, int battery); // 挂坠：在不在底座上、插没插耳机、电量（%）
    int NextEventMin();
    bool PostPresence(const char* state);                           // 球：「arrived」房间空了一阵后来了人、「empty」没人一阵了（大脑按这个开关灯，见 brain/eve/presence.py）                                             // 球：下一个日程还有几分钟（-1 = 今天没有了，-2 = 没连上）

private:
    std::string url_, token_, user_;
    std::string Request(const char* method, const std::string& path, const std::string& body, int* status, int timeout_ms = 0);
    std::string target_;
    std::mutex mutex_;
    std::deque<std::string> queue_;
};

#endif
