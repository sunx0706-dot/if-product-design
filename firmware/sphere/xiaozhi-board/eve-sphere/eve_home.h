// 家里的「时间的事」在板子上的那一半（判断都在 home_clock.c / sphere_logic.c，这里只管和硬件、小智打交道）：
//   - 大脑交代的闹钟、计时器、专注、睡前、做饭步骤、待机样式、位置：球每 10 秒去大脑取一次（eve_cloud），也能经 MCP 工具 self.eve.cmd 直接交过来；
//   - 每秒把系统时间（小智联网时对过）交给行为逻辑；闹钟存进 NVS，断电重启还在；
//   - 闹铃、叮、白噪音：球里自己生成（eve_sounds.c），只在小智没在说话时放；
//   - 天气：每 30 分钟问一次 open-meteo（免费、不用密钥），给待机画面用；
//   - 行为逻辑要告诉大脑的事（「【事件：回家】」「【事件：早上叫醒】」……）：小智空闲时用 WakeWordInvoke 发出去，
//     就像有人对伊芙说了这句话，大脑照着做（说早上好、回家回顾、计时器到了）。
#ifndef EVE_HOME_H
#define EVE_HOME_H

#include <mutex>
#include <string>

#include "eve_cloud.h"

class GlobeDisplay;
class EveCodec;

class EveHome {
public:
    EveHome(GlobeDisplay* display, EveCodec* codec);
    void Start();
    std::string Command(const std::string& json);   // 执行一条命令，返回给大脑看的结果
    std::string Link(const std::string& json) { return cloud_.Link(json); }   // self.eve.link：记住大脑地址

private:
    GlobeDisplay* display_;
    EveCodec* codec_;
    float lat_ = 31.23f, lon_ = 121.47f;             // 天气用的位置（默认上海；大脑按主人的城市设）
    bool alarms_dirty_ = false;
    std::string remind_;                          // 大脑要伊芙主动说的一句（remind 命令），空闲时念
    std::mutex remind_mutex_;
    EveCloud cloud_;                                 // 每 10 秒问大脑有没有给球的命令

    void LoadSettings();
    void SaveAlarms();
    void SaveLocation();
    void ClockLoop();
    void SoundLoop();
    void FetchWeather();
    static void ClockEntry(void* arg);
    static void SoundEntry(void* arg);
};

#endif
