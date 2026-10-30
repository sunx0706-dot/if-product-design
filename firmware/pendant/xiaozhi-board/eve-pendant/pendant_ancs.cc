#include "pendant_ancs.h"

#include <cstring>
#include <map>

#include <esp_log.h>
#include <host/ble_hs.h>
#include <host/util/util.h>
#include <nimble/nimble_port.h>
#include <nimble/nimble_port_freertos.h>
#include <services/gap/ble_svc_gap.h>

#define TAG "PendantAncs"

// ANCS 的 UUID（苹果公开的规范，小端字节序）
static const ble_uuid128_t ANCS_SVC = BLE_UUID128_INIT(0xD0, 0x00, 0x2D, 0x12, 0x1E, 0x4B, 0x0F, 0xA4, 0x99, 0x4E, 0xCE, 0xB5, 0x31, 0xF4, 0x05, 0x79);
static const ble_uuid128_t ANCS_NS = BLE_UUID128_INIT(0xBD, 0x1D, 0xA2, 0x99, 0xE6, 0x25, 0x58, 0x8C, 0xD9, 0x42, 0x01, 0x63, 0x0D, 0x12, 0xBF, 0x9F);
static const ble_uuid128_t ANCS_CP = BLE_UUID128_INIT(0xD9, 0xD9, 0xAA, 0xFD, 0xBD, 0x9B, 0x21, 0x98, 0xA8, 0x49, 0xE1, 0x45, 0xF3, 0xD8, 0xD1, 0x69);
static const ble_uuid128_t ANCS_DS = BLE_UUID128_INIT(0xFB, 0x7B, 0x7C, 0xCE, 0x6A, 0xB3, 0x44, 0xBE, 0xB5, 0x4B, 0xD6, 0x24, 0xE9, 0xC6, 0xEA, 0x22);

static PendantAncs::NotifyFn g_notify;
static PendantAncs::LinkFn g_link;
static uint16_t g_conn = BLE_HS_CONN_HANDLE_NONE;
static uint16_t g_svc_start, g_svc_end, g_ns, g_cp, g_ds;

static std::string app_name(const std::string& id) {
    static const std::map<std::string, std::string> M = {
        {"com.tencent.xin", "微信"}, {"com.apple.MobileSMS", "短信"}, {"com.apple.mobilephone", "电话"},
        {"com.apple.mobilemail", "邮件"}, {"com.tencent.mqq", "QQ"}, {"com.alipay.iphoneclient", "支付宝"},
        {"com.taobao.taobao4iphone", "淘宝"}, {"com.ss.iphone.ugc.Aweme", "抖音"}, {"com.laiwang.DingTalk", "钉钉"}};
    auto it = M.find(id);
    return it == M.end() ? id : it->second;
}

static void advertise();

// 数据源：「取通知详情」的回答：命令 0、通知编号 4 字节、然后一串 (属性号, 长度 2 字节, 内容)
static void on_data(const uint8_t* d, int len) {
    if (len < 5 || d[0] != 0) return;
    std::string app, title, msg;
    int i = 5;
    while (i + 3 <= len) {
        uint8_t id = d[i];
        int n = d[i + 1] | d[i + 2] << 8;
        if (i + 3 + n > len) break;
        std::string v((const char*)d + i + 3, n);
        if (id == 0) app = v; else if (id == 1) title = v; else if (id == 3) msg = v;
        i += 3 + n;
    }
    if (g_notify) g_notify(app_name(app), title, msg);
}

// 通知源：来了一条新通知（事件 0 = 新增）→ 问详情：App、标题（发件人）、内容（最多 120 字节）
static void on_source(const uint8_t* d, int len) {
    if (len < 8 || d[0] != 0 || (d[1] & 0x04)) return;       // 只要新增的、不是「以前的」
    uint8_t req[] = {0, d[4], d[5], d[6], d[7], 0, 1, 32, 0, 3, 120, 0};
    ble_gattc_write_flat(g_conn, g_cp, req, sizeof(req), nullptr, nullptr);
}

static int subscribe(uint16_t val_handle) {
    uint8_t on[2] = {1, 0};
    return ble_gattc_write_flat(g_conn, val_handle + 1, on, 2, nullptr, nullptr);   // CCCD 一般紧跟在值后面
}

static int on_chr(uint16_t conn, const ble_gatt_error* err, const ble_gatt_chr* chr, void*) {
    if (err->status == BLE_HS_EDONE) {
        if (g_ns && g_ds && g_cp) { subscribe(g_ds); subscribe(g_ns); ESP_LOGI(TAG, "iPhone 通知已接上"); }
        return 0;
    }
    if (err->status) return 0;
    if (ble_uuid_cmp(&chr->uuid.u, &ANCS_NS.u) == 0) g_ns = chr->val_handle;
    if (ble_uuid_cmp(&chr->uuid.u, &ANCS_CP.u) == 0) g_cp = chr->val_handle;
    if (ble_uuid_cmp(&chr->uuid.u, &ANCS_DS.u) == 0) g_ds = chr->val_handle;
    (void)conn;
    return 0;
}

static int on_svc(uint16_t conn, const ble_gatt_error* err, const ble_gatt_svc* svc, void*) {
    if (err->status == 0) { g_svc_start = svc->start_handle; g_svc_end = svc->end_handle; return 0; }
    if (err->status == BLE_HS_EDONE && g_svc_start) ble_gattc_disc_all_chrs(conn, g_svc_start, g_svc_end, on_chr, nullptr);
    return 0;
}

static int on_gap(ble_gap_event* ev, void*) {
    switch (ev->type) {
    case BLE_GAP_EVENT_CONNECT:
        if (ev->connect.status != 0) { advertise(); break; }
        g_conn = ev->connect.conn_handle;
        g_ns = g_cp = g_ds = g_svc_start = 0;
        ble_gap_security_initiate(g_conn);                      // ANCS 要配对加密后才给看
        if (g_link) g_link(true);
        break;
    case BLE_GAP_EVENT_ENC_CHANGE:
        if (ev->enc_change.status == 0) ble_gattc_disc_svc_by_uuid(g_conn, &ANCS_SVC.u, on_svc, nullptr);
        break;
    case BLE_GAP_EVENT_REPEAT_PAIRING: {                        // iPhone 那边删了配对又来连：用新的
        ble_gap_conn_desc d;
        ble_gap_conn_find(ev->repeat_pairing.conn_handle, &d);
        ble_store_util_delete_peer(&d.peer_id_addr);
        return BLE_GAP_REPEAT_PAIRING_RETRY;
    }
    case BLE_GAP_EVENT_NOTIFY_RX: {
        uint8_t buf[512];
        uint16_t n = OS_MBUF_PKTLEN(ev->notify_rx.om);
        if (n > sizeof(buf)) n = sizeof(buf);
        ble_hs_mbuf_to_flat(ev->notify_rx.om, buf, n, &n);
        if (ev->notify_rx.attr_handle == g_ns) on_source(buf, n);
        else if (ev->notify_rx.attr_handle == g_ds) on_data(buf, n);
        break;
    }
    case BLE_GAP_EVENT_DISCONNECT:
        g_conn = BLE_HS_CONN_HANDLE_NONE;
        if (g_link) g_link(false);
        advertise();
        break;
    default:
        break;
    }
    return 0;
}

static void advertise() {
    ble_hs_adv_fields f = {};
    f.flags = BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP;
    const char* name = "iF 伊芙";
    f.name = (const uint8_t*)name;
    f.name_len = strlen(name);
    f.name_is_complete = 1;
    ble_gap_adv_set_fields(&f);
    // 「服务请求」里放 ANCS：iPhone 看到就知道这是要通知的配件
    ble_hs_adv_fields rsp = {};
    ble_uuid128_t sol = ANCS_SVC;
    rsp.sol_uuids128 = &sol;
    rsp.sol_num_uuids128 = 1;
    ble_gap_adv_rsp_set_fields(&rsp);
    ble_gap_adv_params p = {};
    p.conn_mode = BLE_GAP_CONN_MODE_UND;
    p.disc_mode = BLE_GAP_DISC_MODE_GEN;
    p.itvl_min = BLE_GAP_ADV_ITVL_MS(500);                     // 慢一点广播，省电
    p.itvl_max = BLE_GAP_ADV_ITVL_MS(700);
    uint8_t own;
    ble_hs_id_infer_auto(0, &own);
    ble_gap_adv_start(own, nullptr, BLE_HS_FOREVER, &p, on_gap, nullptr);
}

static void on_sync() { advertise(); }

static void host_task(void*) {
    nimble_port_run();
    nimble_port_freertos_deinit();
}

void PendantAncs::Start(NotifyFn on_notify, LinkFn on_link) {
    g_notify = std::move(on_notify);
    g_link = std::move(on_link);
    nimble_port_init();
    ble_hs_cfg.sync_cb = on_sync;
    ble_hs_cfg.sm_bonding = 1;
    ble_hs_cfg.sm_sc = 1;
    ble_hs_cfg.sm_mitm = 0;
    ble_hs_cfg.sm_io_cap = BLE_SM_IO_CAP_NO_IO;
    ble_hs_cfg.sm_our_key_dist = BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
    ble_hs_cfg.sm_their_key_dist = BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
    ble_hs_cfg.store_status_cb = ble_store_util_status_rr;
    ble_svc_gap_init();
    ble_svc_gap_device_name_set("iF 伊芙");
    nimble_port_freertos_init(host_task);
}
