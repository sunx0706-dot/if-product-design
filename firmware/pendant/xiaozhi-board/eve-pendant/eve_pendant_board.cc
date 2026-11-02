// 伊芙挂坠主板（hardware/pendant）的小智板级支持：ESP32-S3R8 + 16 MB 闪存，Wi-Fi 连手机热点。
//   声音：2 颗 I2S 麦克风 + 小喇叭；插 USB-C 数字耳机时改走耳机（pendant_codec）
//   显示：圆顶 17×17 小点阵 + 23 颗灯圈 + 振动马达（pendant_display，判断在 pendant_logic.c）
//   按键（圆顶按下去）：按一下说话 / 打断，按两下停（停歌、知道了），长按 3 秒关机（再按一下开机）
//   加速度计：拿起来亮屏；放下不动 2 分钟后屏幕全灭（Wi-Fi 保持，叫它照样应）
//   iPhone 通知（pendant_ancs）、手机落下提醒、导航提示、地点提醒、夜归陪伴：命令从大脑来（eve_cloud）
#include <driver/gpio.h>
#include <driver/i2c_master.h>
#include <esp_adc/adc_cali.h>
#include <esp_adc/adc_cali_scheme.h>
#include <esp_adc/adc_oneshot.h>
#include <esp_log.h>
#include <mbedtls/base64.h>
#include <esp_sleep.h>
#include <esp_timer.h>

#include <cJSON.h>
#include <mutex>
#include <string>
#include <tuple>
#include <vector>

#include "application.h"
#include "button.h"
#include "config.h"
#include "eve_cloud.h"
#include "mcp_server.h"
#include "pendant_ancs.h"
#include "pendant_codec.h"
#include "pendant_display.h"
#include "wifi_board.h"

#define TAG "EvePendant"

class EvePendantBoard : public WifiBoard {
private:
    Button button_;
    PendantDisplay* display_ = nullptr;
    PendantAncs ancs_;
    EveCloud cloud_;
    i2c_master_bus_handle_t i2c_ = nullptr;
    i2c_master_dev_handle_t imu_ = nullptr;
    adc_oneshot_unit_handle_t adc_ = nullptr;
    adc_cali_handle_t cali_ = nullptr;
    bool qi_was_charging_ = false;
    std::mutex inbox_mutex_;
    std::vector<std::tuple<std::string, std::string, std::string>> inbox_;   // 等着转给大脑的通知（蓝牙回调里不能等网络）

    PendantCodec* Codec() {
        static PendantCodec codec;
        return &codec;
    }

    // ---------- 按键 ----------
    void InitializeButton() {
        button_.OnClick([this]() {
            bool handled = false;
            display_->WithPendant([&](pd_t* p) {
                handled = p->walk_ask_until || p->left_behind;     // 夜归时的「还好吗」、手机落下的提醒：按一下 = 知道了
                pd_button(p, PD_BTN_SHORT);
            });
            if (handled) return;
            auto& app = Application::GetInstance();
            if (app.GetDeviceState() == kDeviceStateStarting) { EnterWifiConfigMode(); return; }
            app.ToggleChatState();
        });
        button_.OnDoubleClick([this]() {
            display_->WithPendant([](pd_t* p) { pd_button(p, PD_BTN_DOUBLE); });
            Application::GetInstance().AbortSpeaking(kAbortReasonNone);     // 停：停下正在念的、正在放的
        });
        button_.OnLongPress([this]() { PowerOff(); });
    }

    void PowerOff() {
        ESP_LOGI(TAG, "关机");
        gpio_set_level(LED_EN_GPIO, 0);
        gpio_set_level(OTG_EN_GPIO, 0);
        gpio_set_level(AUDIO_AMP_SD_GPIO, 0);
        esp_sleep_enable_ext0_wakeup(BOOT_BUTTON_GPIO, 0);         // 只有按键能开机
        esp_deep_sleep_start();
    }

    // ---------- 加速度计 LIS3DH：动了就在 INT1 上给一个高电平 ----------
    void InitializeImu() {
        i2c_master_bus_config_t bus = {};
        bus.i2c_port = I2C_NUM_0;
        bus.sda_io_num = I2C_SDA_GPIO;
        bus.scl_io_num = I2C_SCL_GPIO;
        bus.clk_source = I2C_CLK_SRC_DEFAULT;
        bus.glitch_ignore_cnt = 7;
        bus.flags.enable_internal_pullup = false;                  // 板上有 4.7k 上拉
        ESP_ERROR_CHECK(i2c_new_master_bus(&bus, &i2c_));
        i2c_device_config_t dev = {};
        dev.dev_addr_length = I2C_ADDR_BIT_LEN_7;
        dev.device_address = LIS3DH_ADDR;
        dev.scl_speed_hz = 400000;
        ESP_ERROR_CHECK(i2c_master_bus_add_device(i2c_, &dev, &imu_));
        const uint8_t regs[][2] = {
            {0x20, 0x37},   // CTRL_REG1：25 Hz、低功耗、三轴
            {0x21, 0x01},   // CTRL_REG2：INT1 的判断先滤掉重力（高通）
            {0x22, 0x40},   // CTRL_REG3：动作中断 1 → INT1 脚
            {0x23, 0x00},   // CTRL_REG4：±2 g
            {0x24, 0x08},   // CTRL_REG5：中断锁存，读一下 INT1_SRC 才清
            {0x32, 0x08},   // INT1_THS：约 128 mg（轻轻拿起来就算）
            {0x33, 0x01},   // INT1_DURATION
            {0x30, 0x2A},   // INT1_CFG：任意一轴变大
        };
        for (auto& r : regs) i2c_master_transmit(imu_, r, 2, 100);
        gpio_config_t io = {};
        io.pin_bit_mask = 1ULL << IMU_INT_GPIO;
        io.mode = GPIO_MODE_INPUT;
        gpio_config(&io);
    }

    bool ImuMoved() {
        if (!gpio_get_level(IMU_INT_GPIO)) return false;
        uint8_t reg = 0x31, src = 0;                               // INT1_SRC：读了就清
        i2c_master_transmit_receive(imu_, &reg, 1, &src, 1, 100);
        return true;
    }

    // ---------- 电：电池电压、插线 / 无线充、充满 ----------
    void InitializePower() {
        adc_oneshot_unit_init_cfg_t u = {};
        u.unit_id = ADC_UNIT_1;
        adc_oneshot_new_unit(&u, &adc_);
        adc_oneshot_chan_cfg_t c = {};
        c.atten = ADC_ATTEN_DB_12;
        c.bitwidth = ADC_BITWIDTH_DEFAULT;
        adc_oneshot_config_channel(adc_, ADC_CHANNEL_0, &c);       // GPIO1
        adc_cali_curve_fitting_config_t cc = {};
        cc.unit_id = ADC_UNIT_1;
        cc.chan = ADC_CHANNEL_0;
        cc.atten = ADC_ATTEN_DB_12;
        cc.bitwidth = ADC_BITWIDTH_DEFAULT;
        adc_cali_create_scheme_curve_fitting(&cc, &cali_);
        gpio_config_t io = {};
        io.pin_bit_mask = (1ULL << PWR_DET_GPIO) | (1ULL << CHG_STAT_GPIO) | (1ULL << QI_CHG_GPIO) | (1ULL << USB_ID_GPIO);
        io.mode = GPIO_MODE_INPUT;
        gpio_config(&io);
        io.pin_bit_mask = 1ULL << AUDIO_AMP_SD_GPIO;
        io.mode = GPIO_MODE_OUTPUT;
        gpio_config(&io);
        gpio_set_level(AUDIO_AMP_SD_GPIO, 1);
    }

    int BatteryMv() {
        int raw = 0, mv = 0;
        adc_oneshot_read(adc_, ADC_CHANNEL_0, &raw);
        adc_cali_raw_to_voltage(cali_, raw, &mv);
        return mv * 2;                                             // 1 MΩ / 1 MΩ 分压
    }

    static int Percent(int mv) {                                   // 锂电池放电曲线（大概）
        static const int T[][2] = {{4150, 100}, {4050, 90}, {3950, 75}, {3850, 60}, {3780, 45}, {3720, 30}, {3680, 20}, {3620, 10}, {3500, 3}, {3300, 0}};
        for (int i = 1; i < 10; i++)
            if (mv >= T[i][0]) return T[i][1] + (T[i - 1][1] - T[i][1]) * (mv - T[i][0]) / (T[i - 1][0] - T[i][0]);
        return 0;
    }

    void ReadPower(bool earphone) {
        int mv = BatteryMv();
        bool usb = gpio_get_level(PWR_DET_GPIO) && !earphone;       // 插耳机时 USB 口上的电是自己给的
        bool usb_charging = usb && !gpio_get_level(CHG_STAT_GPIO);
        bool qi_charging = !gpio_get_level(QI_CHG_GPIO);
        // 无线充充满后 CHG 脚也是高（和没放上去一样）：刚才还在无线充、电压到了 4.15V、一直没动 → 当作「放在底座上、充满了」
        bool qi_full = qi_was_charging_ && !qi_charging && mv >= 4150;
        if (qi_charging) qi_was_charging_ = true;
        bool full = (usb && !usb_charging) || qi_full;
        display_->WithPendant([&](pd_t* p) {
            if (p->last_motion && p->now - p->last_motion < 3000) qi_was_charging_ = qi_charging;   // 拿起来了：离开底座
            pd_power(p, usb, qi_charging || qi_full, full, Percent(mv));
        });
    }

    // ---------- 大脑交代的事（导航、地点提醒、夜归陪伴） ----------
    std::string Command(const std::string& json) {
        cJSON* o = cJSON_Parse(json.c_str());
        if (!o) return "不是 JSON";
        auto str = [&](const char* k) { const cJSON* v = cJSON_GetObjectItem(o, k); return std::string(cJSON_IsString(v) ? v->valuestring : ""); };
        auto num = [&](const char* k, int d) { const cJSON* v = cJSON_GetObjectItem(o, k); return cJSON_IsNumber(v) ? v->valueint : d; };
        std::string type = str("type"), say, result = "好了";
        display_->WithPendant([&](pd_t* p) {
            if (type == "nav") {
                std::string d = str("dir");
                pd_nav(p, d == "left" ? PD_NAV_LEFT : d == "right" ? PD_NAV_RIGHT : d == "arrive" ? PD_NAV_ARRIVE : d == "none" ? PD_NAV_NONE : PD_NAV_STRAIGHT);
                say = str("text");
            } else if (type == "remind") {
                pd_notification(p, "提醒");
                say = "提醒你：" + str("text");
            } else if (type == "walk") {
                pd_walk(p, num("on", 0), num("every_min", 5));
            } else if (type == "confirm") {
                pd_confirm(p, num("waiting", 0));
            } else if (type == "scene") {
                // 画给你看：大脑给的画面描述（base64，格式见 pixel_scene.h）
                static uint8_t data[PXS_MAX_BYTES];
                std::string b = str("data");
                size_t n = 0;
                if (mbedtls_base64_decode(data, sizeof(data), &n, (const unsigned char*)b.data(), b.size()) != 0 ||
                    pd_scene(p, data, (int)n) != 0) {
                    result = "画面描述不对";
                }
            } else {
                result = "挂坠不认识 " + type;
            }
        });
        cJSON_Delete(o);
        if (!say.empty()) Application::GetInstance().WakeWordInvoke("【念出来】" + say);   // 大脑照着念，不经过模型
        return result;
    }

    void InitializeTools() {
        auto& mcp = McpServer::GetInstance();
        mcp.AddTool("self.eve.link", "记住伊芙大脑的地址（由服务端自动调用）：url 地址、token 密码、user 用户编号",
                    PropertyList({Property("url", kPropertyTypeString), Property("token", kPropertyTypeString), Property("user", kPropertyTypeString)}),
                    [this](const PropertyList& p) -> ReturnValue {
                        cJSON* o = cJSON_CreateObject();
                        cJSON_AddStringToObject(o, "url", p["url"].value<std::string>().c_str());
                        cJSON_AddStringToObject(o, "token", p["token"].value<std::string>().c_str());
                        cJSON_AddStringToObject(o, "user", p["user"].value<std::string>().c_str());
                        char* s = cJSON_PrintUnformatted(o);
                        std::string r = cloud_.Link(s);
                        cJSON_free(s);
                        cJSON_Delete(o);
                        return r;
                    });
        mcp.AddTool("self.eve.cmd", "伊芙大脑交给挂坠的命令（导航、提醒、夜归陪伴，由服务端自动调用）。cmd: 一条 JSON",
                    PropertyList({Property("cmd", kPropertyTypeString)}),
                    [this](const PropertyList& p) -> ReturnValue { return Command(p["cmd"].value<std::string>()); });
        mcp.AddTool("self.power.off", "关机。只在用户明确说「关机」时调用。调用前先简短道别；再按一下圆顶开机",
                    PropertyList(), [this](const PropertyList&) -> ReturnValue {
                        xTaskCreate([](void* a) { vTaskDelay(pdMS_TO_TICKS(2500)); static_cast<EvePendantBoard*>(a)->PowerOff(); }, "off", 2048, this, 3, nullptr);
                        return true;
                    });
    }

    // ---------- 每 100 ms：加速度计、耳机、电、事件；隔几秒取一次大脑的命令 ----------
    void Loop() {
        bool earphone = false;
        int tick = 0, sent_state = -1;
        char event[PD_EVENT_LEN];
        while (true) {
            if (ImuMoved()) display_->WithPendant([](pd_t* p) { pd_moved(p); });
            bool e = !gpio_get_level(USB_ID_GPIO);
            if (e != earphone) {
                earphone = e;
                Codec()->SetEarphone(e);
                display_->WithPendant([&](pd_t* p) { pd_earphone(p, e); });
                ESP_LOGI(TAG, "耳机%s", e ? "插上了" : "拔掉了");
            }
            display_->SetTalkLevel(Codec()->level());
            if (tick % 10 == 0) ReadPower(earphone);
            bool has = false;
            display_->WithPendant([&](pd_t* p) { has = pd_pop_event(p, event); });
            auto& app = Application::GetInstance();
            if (has) app.WakeWordInvoke(event);                    // 告诉大脑（夜归没回应、手机落下了）
            bool docked = false;
            int battery = 0;
            display_->WithPendant([&](pd_t* p) { docked = p->usb || p->qi; battery = p->battery_pct; });
            int state = (docked ? 1 : 0) | (earphone ? 2 : 0) | (battery / 5) << 2;   // 电量每变 5% 也报一次（手机 App 上显示）
            if (state != sent_state && tick % 20 == 0 && cloud_.PostPendantState(docked, earphone, battery)) sent_state = state;   // 大脑据此决定消息要不要直接念（没网时 2 秒试一次）
            decltype(inbox_) out;
            { std::lock_guard<std::mutex> lock(inbox_mutex_); out.swap(inbox_); }
            for (auto& [a, who, text] : out) cloud_.PostInbox(a, who, text);
            if (app.GetDeviceState() == kDeviceStateIdle)          // 大脑的命令一到就收（eve_cloud 一直挂着等），没在说话时执行
                for (auto& cmd : cloud_.PopCmds()) ESP_LOGI(TAG, "命令 %s → %s", cmd.c_str(), Command(cmd).c_str());
            tick++;
            vTaskDelay(pdMS_TO_TICKS(100));
        }
    }

public:
    EvePendantBoard() : button_(BOOT_BUTTON_GPIO) {
        display_ = new PendantDisplay();
        InitializePower();
        InitializeImu();
        InitializeButton();
        InitializeTools();
        cloud_.Load();
        cloud_.Listen("pendant");
        ancs_.Start(
            [this](const std::string& app, const std::string& sender, const std::string& text) {
                display_->WithPendant([&](pd_t* p) { pd_notification(p, app.c_str()); });
                std::lock_guard<std::mutex> lock(inbox_mutex_);
                if (inbox_.size() < 20) inbox_.emplace_back(app, sender, text);   // 转给大脑：主人问「谁找我」时就知道
            },
            [this](bool connected) { display_->WithPendant([&](pd_t* p) { pd_phone_link(p, connected); }); });
        xTaskCreate([](void* a) { static_cast<EvePendantBoard*>(a)->Loop(); }, "pendant", 6144, this, 3, nullptr);
    }

    AudioCodec* GetAudioCodec() override { return Codec(); }
    Display* GetDisplay() override { return display_; }
};

DECLARE_BOARD(EvePendantBoard);
