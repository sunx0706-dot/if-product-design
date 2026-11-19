#include "eve_cloud.h"

#include <cJSON.h>
#include <esp_log.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <nvs.h>

#include "board.h"

#define TAG "EveCloud"

static std::string nvs_str(nvs_handle_t h, const char* key) {
    size_t len = 0;
    if (nvs_get_str(h, key, nullptr, &len) != ESP_OK || len == 0) return "";
    std::string s(len, '\0');
    nvs_get_str(h, key, s.data(), &len);
    s.resize(len - 1);
    return s;
}

void EveCloud::Load() {
    nvs_handle_t h;
    if (nvs_open("eve_cloud", NVS_READONLY, &h) != ESP_OK) return;
    url_ = nvs_str(h, "url");
    token_ = nvs_str(h, "token");
    user_ = nvs_str(h, "user");
    nvs_close(h);
}

std::string EveCloud::Link(const std::string& json) {
    cJSON* o = cJSON_Parse(json.c_str());
    if (!o) return "不是 JSON";
    auto get = [&](const char* k) {
        const cJSON* v = cJSON_GetObjectItem(o, k);
        return std::string(cJSON_IsString(v) ? v->valuestring : "");
    };
    std::string url = get("url"), token = get("token"), user = get("user");
    cJSON_Delete(o);
    if (url.empty() || user.empty()) return "缺少地址或用户";
    while (!url.empty() && url.back() == '/') url.pop_back();
    url_ = url; token_ = token; user_ = user;
    nvs_handle_t h;
    if (nvs_open("eve_cloud", NVS_READWRITE, &h) == ESP_OK) {
        nvs_set_str(h, "url", url_.c_str());
        nvs_set_str(h, "token", token_.c_str());
        nvs_set_str(h, "user", user_.c_str());
        nvs_commit(h);
        nvs_close(h);
    }
    ESP_LOGI(TAG, "连上大脑：%s（用户 %s）", url_.c_str(), user_.c_str());
    return "好了";
}

std::string EveCloud::Request(const char* method, const std::string& path, const std::string& body, int* status, int timeout_ms) {
    *status = 0;
    auto http = Board::GetInstance().GetNetwork()->CreateHttp(0);
    if (timeout_ms) http->SetTimeout(timeout_ms);
    http->SetHeader("Authorization", "Bearer " + token_);
    if (!body.empty()) {
        http->SetHeader("Content-Type", "application/json");
        http->SetContent(std::string(body));
    }
    // 小智（ESP-IDF 6 以后）的 Open / GetStatusCode 返回「结果或错误」
    if (auto opened = http->Open(method, url_ + path); !opened) {
        ESP_LOGW(TAG, "连不上大脑：%s", opened.error().ToString().c_str());
        return "";
    }
    auto code = http->GetStatusCode();
    if (!code) return "";
    *status = *code;
    std::string out = http->ReadAll();
    http->Close();
    return out;
}

std::vector<std::string> EveCloud::TakeCmds(const char* target, int wait_s) {
    std::vector<std::string> cmds;
    if (!Linked()) return cmds;
    int status;
    std::string path = "/v1/users/" + user_ + "/device_cmds?target=" + target;
    if (wait_s) path += "&wait=" + std::to_string(wait_s);
    std::string body = Request("GET", path, "", &status, wait_s ? (wait_s + 15) * 1000 : 0);
    if (status != 200) return cmds;
    cJSON* o = cJSON_Parse(body.c_str());
    const cJSON* list = o ? cJSON_GetObjectItem(o, "cmds") : nullptr;
    const cJSON* it;
    cJSON_ArrayForEach(it, list) {
        char* s = cJSON_PrintUnformatted(it);
        cmds.emplace_back(s);
        cJSON_free(s);
    }
    cJSON_Delete(o);
    return cmds;
}

void EveCloud::Listen(const char* target) {
    target_ = target;
    xTaskCreate([](void* arg) {
        auto* self = static_cast<EveCloud*>(arg);
        while (true) {
            if (!self->Linked()) {                                 // 还没拿到大脑地址：等插件交过来
                vTaskDelay(pdMS_TO_TICKS(5000));
                continue;
            }
            int64_t t0 = esp_log_timestamp();
            auto cmds = self->TakeCmds(self->target_.c_str(), 25);
            if (!cmds.empty()) {
                std::lock_guard<std::mutex> lock(self->mutex_);
                for (auto& c : cmds) self->queue_.push_back(std::move(c));
            }
            // 正常是挂了 25 秒才回；很快就回而且是空的 = 网络不通或大脑出错：歇 5 秒再试，别一直刷
            if (cmds.empty() && esp_log_timestamp() - t0 < 2000) vTaskDelay(pdMS_TO_TICKS(5000));
        }
    }, "eve_listen", 6144, this, 3, nullptr);
}

std::vector<std::string> EveCloud::PopCmds() {
    std::lock_guard<std::mutex> lock(mutex_);
    std::vector<std::string> out(queue_.begin(), queue_.end());
    queue_.clear();
    return out;
}

bool EveCloud::PostInbox(const std::string& app, const std::string& sender, const std::string& text) {
    if (!Linked()) return false;
    cJSON* o = cJSON_CreateObject();
    cJSON_AddStringToObject(o, "app", app.c_str());
    cJSON_AddStringToObject(o, "sender", sender.c_str());
    cJSON_AddStringToObject(o, "text", text.c_str());
    char* s = cJSON_PrintUnformatted(o);
    std::string body(s);
    cJSON_free(s);
    cJSON_Delete(o);
    int status;
    Request("POST", "/v1/users/" + user_ + "/inbox", body, &status);
    return status == 200;
}

bool EveCloud::PostPresence(const char* state) {
    if (!Linked()) return false;
    int status;
    Request("POST", "/v1/users/" + user_ + "/presence", std::string("{\"state\":\"") + state + "\"}", &status);
    return status == 200;
}

int EveCloud::NextEventMin() {
    if (!Linked()) return -2;
    int status;
    std::string body = Request("GET", "/v1/users/" + user_ + "/glance", "", &status);
    if (status != 200) return -2;
    cJSON* o = cJSON_Parse(body.c_str());
    const cJSON* v = o ? cJSON_GetObjectItem(o, "next_event_min") : nullptr;
    int m = cJSON_IsNumber(v) ? v->valueint : -1;
    cJSON_Delete(o);
    return m;
}

bool EveCloud::PostPendantState(bool docked, bool earphone, int battery) {
    if (!Linked()) return false;
    int status;
    Request("POST", "/v1/users/" + user_ + "/pendant_state",
            std::string("{\"docked\":") + (docked ? "true" : "false") + ",\"earphone\":" + (earphone ? "true" : "false") +
            ",\"battery\":" + std::to_string(battery) + "}", &status);
    return status == 200;
}
