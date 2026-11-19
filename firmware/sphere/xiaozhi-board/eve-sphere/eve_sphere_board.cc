// 伊芙球内主板（hardware/sphere-board）的小智板级支持：ESP32-P4 + ESP32-C5（Wi-Fi，经 SDIO）。
#include <driver/gpio.h>
#include <driver/i2c_master.h>
#include <esp_log.h>
#include <mbedtls/base64.h>

#include <cstdio>
#include <string>

#include "application.h"
#include "button.h"
#include "config.h"
#include "eve_codec.h"
#include "eve_home.h"
#include "eve_video.h"
#include "globe_display.h"
#include "mcp_server.h"
#include "person_detector.h"
#include "wifi_board.h"

#define TAG "EveSphere"

// ---------- 本地口令：断网也能用（小智的离线命令词引擎 MultiNet 和唤醒词「你好伊芙」一起听；install.sh 给小智打了个小补丁把这些转过来） ----------
static GlobeDisplay* g_eve_display = nullptr;
extern "C" const char* const* eve_offline_commands() {
    // 每两项一组：拼音（MultiNet 要的写法，字之间空格）、伊芙的口令名（sphere_logic.c 的 eve_local_command）
    static const char* const kCmds[] = {
        "kai deng", "light_on",          // 开灯
        "guan deng", "light_off",        // 关灯
        "ji dian le", "time",            // 几点了
        "bie xiang le", "alarm_stop",    // 别响了
        "zai shui wu fen zhong", "snooze",   // 再睡五分钟
        "shui jiao le", "sleep",         // 睡觉了
        nullptr};
    return kCmds;
}
extern "C" void eve_offline_command(const char* key) {
    ESP_LOGI("EveSphere", "本地口令：%s", key);
    if (g_eve_display) g_eve_display->WithEve([key](eve_t* e) { eve_local_command(e, key); });
}

class EveSphereBoard : public WifiBoard {
private:
    Button boot_button_;
    i2c_master_bus_handle_t camera_i2c_ = nullptr;
    EveVideo* camera_ = nullptr;
    GlobeDisplay* display_ = nullptr;
    EveHome* home_ = nullptr;          // 闹钟、计时器、专注、睡前、天气（断网也照常）
    PersonDetector* person_ = nullptr;

    EveCodec* Codec() {
        static EveCodec codec(AUDIO_SAMPLE_RATE, AUDIO_I2S_GPIO_BCLK, AUDIO_I2S_GPIO_WS, AUDIO_I2S_GPIO_DOUT,
                              AUDIO_I2S_GPIO_DIN, AUDIO_I2S_GPIO_DIN2);
        return &codec;
    }

    void InitializeButtons() {
        boot_button_.OnClick([this]() {
            auto& app = Application::GetInstance();
            if (app.GetDeviceState() == kDeviceStateStarting) {
                EnterWifiConfigMode();
                return;
            }
            app.ToggleChatState();
        });
    }

    void InitializeCamera() {
        // 摄像头电源使能、I2C（摄像头的寄存器配置走这里）
        gpio_config_t io = {};
        io.pin_bit_mask = 1ULL << CAMERA_EN_GPIO;
        io.mode = GPIO_MODE_OUTPUT;
        gpio_config(&io);
        gpio_set_level(CAMERA_EN_GPIO, 1);

        i2c_master_bus_config_t bus = {};
        bus.i2c_port = CAMERA_I2C_PORT;
        bus.sda_io_num = CAMERA_I2C_SDA;
        bus.scl_io_num = CAMERA_I2C_SCL;
        bus.clk_source = I2C_CLK_SRC_DEFAULT;
        bus.glitch_ignore_cnt = 7;
        ESP_ERROR_CHECK(i2c_new_master_bus(&bus, &camera_i2c_));

        esp_video_init_csi_config_t csi = {};
        csi.sccb_config.init_sccb = false;
        csi.sccb_config.i2c_handle = camera_i2c_;
        csi.sccb_config.freq = 400000;
        csi.reset_pin = CAMERA_RESET_PIN;
        csi.pwdn_pin = CAMERA_PWDN_PIN;
        esp_video_init_config_t video = {};
        video.csi = &csi;
        camera_ = new EveVideo(video);
        InitializeHatSensor();
        // 找人：看到人 / 人走了、人在哪个方向 → 伊芙的行为逻辑（醒过来、眼睛跟着看、偏得多就转身）
        person_ = new PersonDetector(camera_, [this](bool present, float az, float el, float size) { display_->SetPerson(present, az, el, size); });
    }

    // 球顶的磁场芯片（TMAG5273A1 或 A2，I2C 地址都是 0x35，和摄像头共用一条 I2C；小板见 hardware/hat-sensor）：
    // 每 200 ms 读一次 Z 方向的磁场，交给伊芙的行为逻辑认出戴的是发箍、头盔还是什么都没戴（eve_magnet）。
    // 没装这块小板（读不到）就当什么都没戴。
    i2c_master_dev_handle_t hat_ = nullptr;
    float hat_range_mt_ = 40.0f;
    void InitializeHatSensor() {
        i2c_device_config_t dev = {};
        dev.dev_addr_length = I2C_ADDR_BIT_LEN_7;
        dev.device_address = 0x35;
        dev.scl_speed_hz = 400000;
        if (i2c_master_bus_add_device(camera_i2c_, &dev, &hat_) != ESP_OK) return;
        // SENSOR_CONFIG_1（0x02）= 0x40：只量 Z；DEVICE_CONFIG_2（0x01）= 0x02：一直量（连续模式）。量程默认 ±40 mT
        const uint8_t cfg1[2] = {0x02, 0x40}, cfg2[2] = {0x01, 0x02};
        if (i2c_master_transmit(hat_, cfg1, 2, 50) != ESP_OK || i2c_master_transmit(hat_, cfg2, 2, 50) != ESP_OK) {
            ESP_LOGW(TAG, "球顶的磁场芯片没装或没接好：头盔认不出来（不影响别的）");
            i2c_master_bus_rm_device(hat_);
            hat_ = nullptr;
            return;
        }
        // DEVICE_ID（0x0D）低 2 位：1 = A1（量程 ±40 mT），2 = A2（±133 mT）。两种都能用，换算不一样
        const uint8_t idr = 0x0D;
        uint8_t id = 1;
        i2c_master_transmit_receive(hat_, &idr, 1, &id, 1, 50);
        hat_range_mt_ = (id & 0x3) == 2 ? 133.0f : 40.0f;
        xTaskCreate([](void* a) { static_cast<EveSphereBoard*>(a)->HatLoop(); }, "hat", 3072, this, 2, nullptr);
    }
    void HatLoop() {
        while (true) {
            const uint8_t reg = 0x16;                               // Z_MSB_RESULT、Z_LSB_RESULT
            uint8_t b[2];
            if (i2c_master_transmit_receive(hat_, &reg, 1, b, 2, 50) == ESP_OK) {
                float mt = (int16_t)((b[0] << 8) | b[1]) * hat_range_mt_ / 32768.0f;
                display_->WithEve([mt](eve_t* e) { eve_magnet(e, mt); });
            }
            vTaskDelay(pdMS_TO_TICKS(200));
        }
    }

    // 语音能控制的：氛围灯、放歌时的灯效、亮度、关机
    void InitializeTools() {
        auto& mcp = McpServer::GetInstance();
        mcp.AddTool("self.power.off",
                    "关机。只在用户明确说「关机」时调用；说「休息」「睡觉」「安静一会儿」不要关机（伊芙自己会休息）。"
                    "关机后整个球全黑、不再说话，要碰一下底座右前方的指纹区才会开机。调用前先简短道别",
                    PropertyList(),
                    [this](const PropertyList&) -> ReturnValue {
                        display_->PowerOff();
                        return true;
                    });
        mcp.AddTool("self.fingerprint.enroll",
                    "录入付款用的指纹。用户说「录指纹」「录入指纹」「加一个指纹」时调用。slot: 编号 1–200，家里每个人用不同编号（不知道就用 1，第二个人用 2）。"
                    "调用后告诉用户：把手指平放在底座右前方的圆形指纹区，听到提示后抬起，再按一次；录好了会再告诉你",
                    PropertyList({Property("slot", kPropertyTypeInteger, 1, 1, 200)}),
                    [this](const PropertyList& p) -> ReturnValue {
                        int slot = p["slot"].value<int>();
                        display_->WithEve([slot](eve_t* e) { eve_fp_enroll(e, slot); });
                        return true;
                    });
        mcp.AddTool("self.fingerprint.delete",
                    "删除指纹。slot: 要删的编号 1–200；0 = 全部删除（只在用户明确说「删掉所有指纹」时用 0）",
                    PropertyList({Property("slot", kPropertyTypeInteger, 0, 0, 200)}),
                    [this](const PropertyList& p) -> ReturnValue {
                        int slot = p["slot"].value<int>();
                        display_->WithEve([slot](eve_t* e) { eve_fp_delete(e, slot); });
                        return true;
                    });
        mcp.AddTool("self.light.ambient",
                    "整个球当氛围灯。on: 开 / 关；color: 颜色，#RRGGBB；style: solid 常亮 / breathe 呼吸 / aurora 极光",
                    PropertyList({Property("on", kPropertyTypeBoolean, true), Property("color", kPropertyTypeString, std::string("#FF9650")),
                                  Property("style", kPropertyTypeString, std::string("breathe"))}),
                    [this](const PropertyList& p) -> ReturnValue {
                        unsigned r = 255, g = 150, b = 80;
                        std::string c = p["color"].value<std::string>();
                        if (c.size() == 7 && c[0] == '#') sscanf(c.c_str() + 1, "%02x%02x%02x", &r, &g, &b);
                        std::string s = p["style"].value<std::string>();
                        ambient_style_t style = s == "solid" ? AMBIENT_SOLID : s == "aurora" ? AMBIENT_AURORA : AMBIENT_BREATHE;
                        display_->SetAmbient(p["on"].value<bool>(), (uint8_t)r, (uint8_t)g, (uint8_t)b, style);
                        bool helmet = false;
                        display_->WithEve([&](eve_t* e) { helmet = e->globe.accessory == GLOBE_ACC_HELMET; });
                        if (helmet && p["on"].value<bool>())
                            return std::string("戴着头盔：现在只有脸那一块和下面一圈亮。要整个球都亮，请先把头盔摘下来（摘了会自动整球亮）");
                        return true;
                    });
        mcp.AddTool("self.light.music", "放歌时整个球跟着音乐流动。on: 开 / 关",
                    PropertyList({Property("on", kPropertyTypeBoolean, true)}),
                    [this](const PropertyList& p) -> ReturnValue {
                        display_->SetMusic(p["on"].value<bool>());
                        return true;
                    });
        // 放歌时大脑（经小智服务端的 eve_device 插件）把这首歌的封面交过来：24×24 RGB，base64
        mcp.AddTool("self.light.cover", "放歌时在球上显示这首歌的专辑封面（由服务端自动调用）。cover: 24×24 RGB 的 base64；title: 歌名",
                    PropertyList({Property("cover", kPropertyTypeString), Property("title", kPropertyTypeString, std::string(""))}),
                    [this](const PropertyList& p) -> ReturnValue {
                        static uint8_t rgb[GLOBE_COVER_N * GLOBE_COVER_N * 3];
                        std::string b = p["cover"].value<std::string>();
                        size_t n = 0;
                        if (mbedtls_base64_decode(rgb, sizeof(rgb), &n, (const unsigned char*)b.data(), b.size()) != 0 ||
                            n != sizeof(rgb)) {
                            return std::string("封面数据不对");
                        }
                        display_->SetCover(rgb);
                        return true;
                    });
        // 闹钟、计时器、专注、睡前、做饭步骤、待机样式、位置：大脑整理好一条 JSON 交过来（见 eve_home.cc）
        mcp.AddTool("self.eve.cmd", "伊芙大脑交给球的命令（闹钟、计时器、专注、睡前等，由服务端自动调用）。cmd: 一条 JSON",
                    PropertyList({Property("cmd", kPropertyTypeString)}),
                    [this](const PropertyList& p) -> ReturnValue { return home_->Command(p["cmd"].value<std::string>()); });
        mcp.AddTool("self.eve.link", "记住伊芙大脑的地址（由服务端自动调用）：url 地址、token 密码、user 用户编号",
                    PropertyList({Property("url", kPropertyTypeString), Property("token", kPropertyTypeString), Property("user", kPropertyTypeString)}),
                    [this](const PropertyList& p) -> ReturnValue {
                        std::string j = std::string("{\"url\":\"") + p["url"].value<std::string>() + "\",\"token\":\"" +
                                        p["token"].value<std::string>() + "\",\"user\":\"" + p["user"].value<std::string>() + "\"}";
                        return home_->Link(j);
                    });
        mcp.AddTool("self.light.brightness", "球的整体亮度，0–100",
                    PropertyList({Property("brightness", kPropertyTypeInteger, 80, 0, 100)}),
                    [this](const PropertyList& p) -> ReturnValue {
                        display_->SetBrightness((uint8_t)(p["brightness"].value<int>() * 255 / 100));
                        return true;
                    });
    }

public:
    EveSphereBoard() : boot_button_(BOOT_BUTTON_GPIO) {
        display_ = new GlobeDisplay(Codec());
        g_eve_display = display_;
        home_ = new EveHome(display_, Codec());
        InitializeButtons();
        InitializeCamera();
        InitializeTools();
        person_->Start();
        home_->Start();
    }

    AudioCodec* GetAudioCodec() override { return Codec(); }
    Display* GetDisplay() override { return display_; }
    Camera* GetCamera() override { return camera_; }
};

DECLARE_BOARD(EveSphereBoard);
