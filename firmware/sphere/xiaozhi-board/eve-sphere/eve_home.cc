#include "eve_home.h"

#include <cstdlib>
#include <cstring>
#include <ctime>
#include <vector>

#include <cJSON.h>
#include <esp_log.h>
#include <mbedtls/base64.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <nvs.h>

#include "application.h"
#include "board.h"
#include "eve_codec.h"
#include "globe_display.h"

extern "C" {
#include "eve_sounds.h"
}

#define TAG "EveHome"

static constexpr int kWeatherEveryS = 30 * 60;
static constexpr int kGlanceEveryS = 5 * 60;
static constexpr int kRoomEmptyS = 10 * 60;                     // 摄像头这么久没看到人，再看到就算「有人来了」
static constexpr int kRoomOffS = 30 * 60;                       // 没人这么久：告诉大脑「没人了」（关灯）                    // 下一个日程还有几分钟（待机画面走近了显示）

EveHome::EveHome(GlobeDisplay* display, EveCodec* codec) : display_(display), codec_(codec) {}

void EveHome::Start() {
    // 时区：默认北京时间；大脑的 location 命令可以带 tz（POSIX 写法，比如 "JST-9"）
    setenv("TZ", "CST-8", 1);
    tzset();
    LoadSettings();
    cloud_.Load();
    cloud_.Listen("sphere");                                    // 大脑的命令一到就收（见 eve_cloud.h）
    xTaskCreate(ClockEntry, "eve_clock", 6144, this, 3, nullptr);
    xTaskCreate(SoundEntry, "eve_sound", 4096, this, 4, nullptr);
}

void EveHome::ClockEntry(void* arg) { static_cast<EveHome*>(arg)->ClockLoop(); }
void EveHome::SoundEntry(void* arg) { static_cast<EveHome*>(arg)->SoundLoop(); }

// ---------- 存设置（NVS） ----------

void EveHome::LoadSettings() {
    nvs_handle_t h;
    if (nvs_open("eve", NVS_READONLY, &h) != ESP_OK) return;
    static uint8_t buf[HC_SAVE_SIZE];
    size_t len = sizeof(buf);
    if (nvs_get_blob(h, "alarms", buf, &len) == ESP_OK) {
        display_->WithEve([&](eve_t* e) { hc_load(&e->hc, buf, (uint32_t)len); });
    }
    int32_t v;
    if (nvs_get_i32(h, "lat", &v) == ESP_OK) lat_ = v / 10000.0f;
    if (nvs_get_i32(h, "lon", &v) == ESP_OK) lon_ = v / 10000.0f;
    uint8_t st;
    if (nvs_get_u8(h, "standby", &st) == ESP_OK) display_->WithEve([&](eve_t* e) { eve_standby(e, (standby_style_t)st); });
    nvs_close(h);
}

void EveHome::SaveAlarms() {
    static uint8_t buf[HC_SAVE_SIZE];
    uint32_t n = 0;
    display_->WithEve([&](eve_t* e) { n = hc_save(&e->hc, buf); });
    nvs_handle_t h;
    if (nvs_open("eve", NVS_READWRITE, &h) != ESP_OK) return;
    nvs_set_blob(h, "alarms", buf, n);
    nvs_commit(h);
    nvs_close(h);
}

void EveHome::SaveLocation() {
    nvs_handle_t h;
    if (nvs_open("eve", NVS_READWRITE, &h) != ESP_OK) return;
    nvs_set_i32(h, "lat", (int32_t)(lat_ * 10000));
    nvs_set_i32(h, "lon", (int32_t)(lon_ * 10000));
    nvs_commit(h);
    nvs_close(h);
}

// ---------- 大脑交代的事 ----------

static int json_int(const cJSON* o, const char* k, int def) {
    const cJSON* v = cJSON_GetObjectItem(o, k);
    return cJSON_IsNumber(v) ? v->valueint : def;
}

static std::string json_str(const cJSON* o, const char* k) {
    const cJSON* v = cJSON_GetObjectItem(o, k);
    return cJSON_IsString(v) ? v->valuestring : "";
}

std::string EveHome::Command(const std::string& json) {
    cJSON* o = cJSON_Parse(json.c_str());
    if (!o) return "命令不是 JSON";
    std::string type = json_str(o, "type"), result = "好了";
    uint32_t now = 0;
    display_->WithEve([&](eve_t* e) {
        now = e->now;
        if (type == "alarm_set") {
            int hh = -1, mm = -1;
            sscanf(json_str(o, "time").c_str(), "%d:%d", &hh, &mm);
            uint8_t days = 0;                                     // 大脑给 1–7（周一到周日）
            const cJSON* d = cJSON_GetObjectItem(o, "days");
            const cJSON* it;
            cJSON_ArrayForEach(it, d) if (cJSON_IsNumber(it) && it->valueint >= 1 && it->valueint <= 7) days |= 1u << (it->valueint - 1);
            uint16_t id = hc_alarm_set(&e->hc, (uint16_t)json_int(o, "id", 0), hh, mm, days, json_int(o, "sunrise_min", 0),
                                       json_str(o, "label").c_str());
            result = id ? "闹钟设好了" : "闹钟没设上（时间不对或者满了）";
            alarms_dirty_ = id != 0;
        } else if (type == "alarm_delete") {
            hc_alarm_delete(&e->hc, (uint16_t)json_int(o, "id", 0));
            alarms_dirty_ = true;
        } else if (type == "alarm_stop") {
            eve_alarm_stop(e);
        } else if (type == "alarm_snooze") {
            eve_alarm_snooze(e);
        } else if (type == "timer_start") {
            result = hc_timer_start(&e->hc, now, (uint32_t)json_int(o, "seconds", 60), json_str(o, "label").c_str()) ? "开始计时" : "计时器满了";
        } else if (type == "timer_cancel") {
            std::string label = json_str(o, "label");
            for (auto& t : e->hc.timers)
                if (t.id && (label.empty() || label == t.label)) hc_timer_cancel(&e->hc, t.id);
        } else if (type == "focus_start") {
            hc_focus_start(&e->hc, now, json_int(o, "work_min", 25), json_int(o, "break_min", 5), json_int(o, "rounds", 4));
        } else if (type == "focus_stop") {
            hc_focus_stop(&e->hc);
        } else if (type == "bedtime") {
            std::string n = json_str(o, "noise");
            eve_bedtime(e, json_int(o, "dim_min", 15), n == "white" ? 1 : n == "rain" ? 2 : n == "waves" ? 3 : 0);
        } else if (type == "steps") {
            eve_steps(e, json_int(o, "step", 0), json_int(o, "total", 0));
        } else if (type == "standby") {
            std::string s = json_str(o, "style");
            standby_style_t st = s == "eyes" ? STANDBY_EYES : s == "minimal" ? STANDBY_MINIMAL : s == "sky" ? STANDBY_SKY : STANDBY_CLOCK;
            eve_standby(e, st);
            nvs_handle_t h;
            if (nvs_open("eve", NVS_READWRITE, &h) == ESP_OK) { nvs_set_u8(h, "standby", (uint8_t)st); nvs_commit(h); nvs_close(h); }
        } else if (type == "remind") {                          // 大脑要伊芙主动说一句（出门提醒……）：空闲时照着念
            std::lock_guard<std::mutex> lk(remind_mutex_);
            remind_ = json_str(o, "text");
        } else if (type == "location") {
            const cJSON* la = cJSON_GetObjectItem(o, "lat");
            const cJSON* lo = cJSON_GetObjectItem(o, "lon");
            if (cJSON_IsNumber(la) && cJSON_IsNumber(lo)) { lat_ = (float)la->valuedouble; lon_ = (float)lo->valuedouble; }
            std::string tz = json_str(o, "tz");
            if (!tz.empty()) { setenv("TZ", tz.c_str(), 1); tzset(); }
        } else {
            result = "不认识的命令 " + type;
        }
    });
    if (type == "location") { SaveLocation(); FetchWeather(); }
    if (alarms_dirty_) { SaveAlarms(); alarms_dirty_ = false; }
    cJSON_Delete(o);
    return result;
}

// ---------- 每秒：时间、天气、要告诉大脑的事 ----------

void EveHome::FetchWeather() {
    // 小智联网的接口（新版）；老版本小智是 Board::GetInstance().CreateHttp()，装的时候按版本核对
    auto http = Board::GetInstance().GetNetwork()->CreateHttp(0);
    char url[200];
    snprintf(url, sizeof(url),
             "https://api.open-meteo.com/v1/forecast?latitude=%.3f&longitude=%.3f&current=temperature_2m,weather_code",
             lat_, lon_);
    if (!http->Open("GET", url)) return;
    std::string body = http->ReadAll();
    http->Close();
    cJSON* o = cJSON_Parse(body.c_str());
    const cJSON* cur = o ? cJSON_GetObjectItem(o, "current") : nullptr;
    if (cur) {
        const cJSON* t = cJSON_GetObjectItem(cur, "temperature_2m");
        int code = json_int(cur, "weather_code", 2);
        int temp = cJSON_IsNumber(t) ? (int)(t->valuedouble + (t->valuedouble >= 0 ? 0.5 : -0.5)) : 0;
        display_->WithEve([&](eve_t* e) { eve_weather(e, (weather_t)hc_weather_from_wmo(code), temp); });
        ESP_LOGI(TAG, "天气：代码 %d，%d°", code, temp);
    }
    cJSON_Delete(o);
}

void EveHome::ClockLoop() {
    int weather_in = 10;                                          // 开机 10 秒后先拿一次天气
    int glance_in = 15;
    int no_person_s = kRoomEmptyS;                                // 开机时当作房间是空的
    bool told_empty = true;
    char event[EVE_EVENT_LEN];
    while (true) {
        time_t now = time(nullptr);
        struct tm lt;
        localtime_r(&now, &lt);
        hc_time_t w = {};
        w.valid = lt.tm_year >= 2025 - 1900;                       // 还没对过时间时是 1970 年
        w.hh = (uint8_t)lt.tm_hour;
        w.mm = (uint8_t)lt.tm_min;
        w.ss = (uint8_t)lt.tm_sec;
        w.wday = (uint8_t)((lt.tm_wday + 6) % 7);                  // tm：0 = 周日 → 我们：0 = 周一
        bool has_event = false;
        auto& app = Application::GetInstance();
        bool idle = app.GetDeviceState() == kDeviceStateIdle;
        display_->WithEve([&](eve_t* e) {
            eve_set_time(e, &w);
            if (idle && !e->ringing) has_event = eve_pop_event(e, event);   // 闹钟在响时先不说话
        });
        std::string say;
        if (idle && !has_event) { std::lock_guard<std::mutex> lk(remind_mutex_); say.swap(remind_); }
        if (!say.empty()) app.WakeWordInvoke("【念出来】" + say);   // 大脑照着念，不经过模型（和挂坠的提醒一样）
        if (has_event) {
            ESP_LOGI(TAG, "告诉大脑：%s", event);
            app.WakeWordInvoke(event);                            // 像有人对伊芙说了这句话；断网时这句就丢了（闹钟、计时器本身不受影响）
        }
        for (auto& cmd : cloud_.PopCmds()) ESP_LOGI(TAG, "命令 %s → %s", cmd.c_str(), Command(cmd).c_str());   // 大脑的命令（在哪说的都能送到）
        if (--weather_in <= 0) {
            weather_in = kWeatherEveryS;
            FetchWeather();
        }
        bool someone = false;
        display_->WithEve([&](eve_t* e) { someone = e->person != 0; });
        if (someone) {
            if (no_person_s >= kRoomEmptyS) cloud_.PostPresence("arrived");   // 空了一阵的房间来了人：大脑看要不要开灯
            no_person_s = 0;
            told_empty = false;
        } else if (++no_person_s >= kRoomOffS && !told_empty) {
            told_empty = cloud_.PostPresence("empty");
        }
        if (--glance_in <= 0) {
            glance_in = kGlanceEveryS;
            int m = cloud_.NextEventMin();                        // -2 = 没连上：保持原来的，球自己接着往下数
            if (m != -2) display_->WithEve([m](eve_t* e) { eve_next_event(e, m); });
        }
        vTaskDelay(pdMS_TO_TICKS(1000));
    }
}

// ---------- 声音：闹铃、叮、白噪音（只在小智没在说话、没在听的时候放） ----------

void EveHome::SoundLoop() {
    snd_t snd;
    int rate = codec_->output_sample_rate();
    snd_init(&snd, rate);
    std::vector<int16_t> buf(rate / 50);                          // 20 ms 一块
    int chime_left = 0;
    while (true) {
        bool ringing = false;
        int noise = 0, chimes = 0;
        display_->WithEve([&](eve_t* e) {
            ringing = e->ringing;
            noise = e->noise;
            chimes = e->chimes;
            if (chime_left <= 0 && chimes > 0) { e->chimes--; chime_left = snd_chime_samples(&snd); }
        });
        bool idle = Application::GetInstance().GetDeviceState() == kDeviceStateIdle;
        snd_mode_t mode;
        bool play = idle;
        if (ringing) mode = SND_ALARM;
        else if (chime_left > 0) mode = SND_CHIME;
        else if (noise) mode = noise == 1 ? SND_WHITE : noise == 2 ? SND_RAIN : SND_WAVES;
        else play = false;
        if (!play) {
            vTaskDelay(pdMS_TO_TICKS(50));
            continue;
        }
        codec_->EnableOutput(true);
        buf.resize(rate / 50);
        snd_fill(&snd, mode, buf.data(), (int)buf.size());
        if (mode == SND_CHIME) chime_left -= (int)buf.size();
        codec_->OutputData(buf);                                  // 写进 I2S 会阻塞到差不多播完，正好按实时的速度走
    }
}
