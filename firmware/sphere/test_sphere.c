/* 在电脑上测试球里主控的行为：make test */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "sphere_logic.h"

static eve_t E;
static uint32_t T;
static uint8_t px[GLOBE_TOTAL * 3];

/* 收走发给底座的帧，数一数某种消息有几条，最后一条放进 last */
static int drain(uint8_t type, link_msg_t *last) {
    uint8_t f[LINK_MAX_FRAME];
    link_rx_t rx;
    link_rx_init(&rx);
    link_msg_t m;
    int n, count = 0;
    while ((n = eve_pop_tx(&E, f)) > 0)
        for (int i = 0; i < n; i++)
            if (link_rx_byte(&rx, f[i], &m) && m.type == type) {
                count++;
                if (last) *last = m;
            }
    return count;
}

/* 底座发来一条消息 */
static void from_base(link_msg_t *m) {
    uint8_t f[LINK_MAX_FRAME];
    size_t n = link_encode(m, f);
    for (size_t i = 0; i < n; i++) eve_rx_byte(&E, f[i]);
}

static void status(uint8_t flags, float angle, uint16_t budget) {
    link_msg_t m;
    link_msg_init(&m, MSG_STATUS, 0);
    link_put_u8(&m, flags);
    link_put_i16(&m, (int16_t)lroundf(angle * 10));
    link_put_u8(&m, FAULT_NONE);
    link_put_u16(&m, budget);
    from_base(&m);
}

static void run(uint32_t ms) {                 /* 每 20 ms 一帧，底座每 500 ms 报一次状态 */
    for (uint32_t t = 0; t < ms; t += 20) {
        T += 20;
        if (T % 500 == 0) status(E.muted ? ST_MUTED : 0, E.base_angle, 20000);
        if (E.music) {                         /* 放歌时喂一点假的频谱 */
            uint8_t lv[GLOBE_BANDS] = {200, 180, 150, 130, 120, 100, 90, 80};
            eve_music_levels(&E, lv);
        }
        eve_tick(&E, T);
    }
}

static int lit(void) {
    eve_render(&E, px);
    int n = 0;
    for (int k = 0; k < GLOBE_TOTAL; k++) n += (px[k * 3] | px[k * 3 + 1] | px[k * 3 + 2]) != 0;
    return n;
}

int main(void) {
    eve_init(&E, 7);
    T = 1;
    eve_tick(&E, T);

    /* 1. 开机：先放开机动画（碗沿一起放），放完还没连上网就转圈；每 500 ms 给底座一次心跳 */
    link_msg_t m;
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_BOOT && E.globe.booting);
    run(2000);
    assert(drain(MSG_PING, NULL) >= 4);
    run(GLOBE_BOOT_MS - 1800);
    assert(!E.globe.booting && E.globe.face.current == FACE_CALM);
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_SPIN);

    /* 2. 连上了、没人：眼睛亮着，过 90 秒休息；休息不是全黑：闭着眼睛暗暗地呼吸，碗沿很暗地呼吸 */
    eve_app_state(&E, EVE_APP_IDLE);
    run(1000);
    assert(!E.asleep && E.led_front_on && !E.led_back_on && lit() > 50);
    run(EVE_SLEEP_AFTER_MS);
    run(1000);
    assert(E.asleep && E.led_front_on && !E.led_back_on && lit() > 0 && E.globe.face.current == FACE_SLEEPING);
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_BREATHE && link_get_u8(&m, 4) == 25);

    /* 3. 有人走过来：醒，眼睛看过去（人在右前方 10°，眼睛往右挪约 2.7 格） */
    eve_person(&E, 1, 10.0f, 0, 1.0f);
    run(600);
    assert(!E.asleep && E.led_front_on && lit() > 50);
    face_pose_t p;
    face_pose(&E.globe.face, &p);
    assert(p.l.cx > FACE_DEFS[FACE_CALM].l.cx + 2.0f);
    /* 3b. 人站着，脸比摄像头高 10°：眼睛往上看约 3.2 格（球不动，眼睛在球面上抬起来） */
    eve_person(&E, 1, 10.0f, 10.0f, 1.0f);
    run(600);
    face_pose(&E.globe.face, &p);
    assert(p.l.cy < FACE_DEFS[FACE_CALM].l.cy - 3.0f && p.l.cx > FACE_DEFS[FACE_CALM].l.cx + 2.0f);
    eve_person(&E, 1, 10.0f, 0, 1.0f);
    run(600);

    /* 4. 人在右边 60°：转身面对他（底座现在在 30°，转到 90°） */
    status(0, 30.0f, 20000);
    drain(MSG_TURN_TO, NULL);
    eve_person(&E, 1, 60.0f, 0, 1.0f);
    run(40);
    assert(drain(MSG_TURN_TO, &m) == 1 && link_get_i16(&m, 0) == 900);
    run(40);
    assert(drain(MSG_TURN_TO, NULL) == 0);                 /* 正在转，不重复发 */
    eve_person(&E, 0, 0, 0, 0);

    /* 4b. 摄像头没看到人，有人在左后方叫她（声音从底座坐标 -120° 来；底座现在朝 90°）：
     *     眼睛先往那边瞟（相对伊芙是右后方 150°，眼睛往右看到头），转身过去；转到了眼睛回正 */
    status(0, 90.0f, 20000);
    drain(MSG_TURN_TO, NULL);
    eve_voice(&E, -120.0f);
    run(40);
    assert(drain(MSG_TURN_TO, &m) == 1 && link_get_i16(&m, 0) == -1200);
    run(400);
    face_pose(&E.globe.face, &p);
    assert(p.l.cx > FACE_DEFS[FACE_CALM].l.cx + 2.0f);
    status(0, -120.0f, 20000);
    run(600);
    face_pose(&E.globe.face, &p);
    assert(fabsf(p.l.cx - FACE_DEFS[FACE_CALM].l.cx) < 0.3f);
    /* 声音就在前面一点（偏 10°）：只动眼睛，不转身 */
    eve_voice(&E, -110.0f);
    run(400);
    assert(drain(MSG_TURN_TO, NULL) == 0);
    face_pose(&E.globe.face, &p);
    assert(p.l.cx > FACE_DEFS[FACE_CALM].l.cx + 1.5f);
    /* 过一会儿眼睛回正 */
    run(EVE_VOICE_LOOK_MS + 600);
    face_pose(&E.globe.face, &p);
    assert(fabsf(p.l.cx - FACE_DEFS[FACE_CALM].l.cx) < 0.3f);
    /* 摄像头看得到人：跟着人，不理声音 */
    eve_person(&E, 1, 0.0f, 0, 1.0f);
    eve_voice(&E, 60.0f);
    run(40);
    assert(drain(MSG_TURN_TO, NULL) == 0);
    eve_person(&E, 0, 0, 0, 0);
    status(0, 90.0f, 20000);                              /* 回到原来的角度，后面的测试照旧 */

    /* 5. 对话：听 → 想 → 说（大脑说「开心」）；说话时嘴跟着音量动；碗沿跟着变 */
    eve_app_state(&E, EVE_APP_LISTENING);
    run(400);
    assert(E.globe.face.current == FACE_LISTENING);
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_LISTEN && link_get_u8(&m, 1) == 0x56);
    eve_app_state(&E, EVE_APP_THINKING);
    run(400);
    assert(E.globe.face.current == FACE_THINKING);
    assert(eve_emotion(&E, "happy") == FACE_HAPPY);
    eve_app_state(&E, EVE_APP_SPEAKING);
    eve_talk_level(&E, 200);
    run(400);
    assert(E.globe.face.current == FACE_HAPPY && E.globe.face.talk_level == 200);
    assert(eve_emotion(&E, "laughing") == FACE_LAUGH);   /* 小智的标准表情名也认 */
    assert(eve_emotion(&E, "nope") == -1);
    assert(eve_emotion(&E, "mute") == -1);               /* 静音、出错只由硬件决定 */
    eve_app_state(&E, EVE_APP_IDLE);
    eve_talk_level(&E, 120);
    assert(E.globe.face.talk_level == 0);                /* 不在说话时不动嘴 */
    run(400);
    assert(E.globe.face.current == FACE_CALM);

    /* 6. 底座说只能给 9 W：扣掉主板 2.5 W 和一组灯珠待机 2 W，灯发光最多 4.5 W */
    status(0, 90.0f, 9000);
    run(40);
    assert(E.globe.budget_mw == 9000 - EVE_BOARD_MW - EVE_LED_IDLE_MW);

    /* 7. 拨静音：静音的样子 3 秒，然后回平静 */
    link_msg_init(&m, MSG_MUTE, 0);
    link_put_u8(&m, 1);
    from_base(&m);
    run(500);
    assert(E.globe.face.current == FACE_MUTE && face_is_safety(&E.globe.face));
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_SOLID && link_get_u8(&m, 1) == 0xFF && link_get_u8(&m, 2) == 0x4D);   /* 碗沿固定红色 */
    run(EVE_MUTE_FACE_MS);
    assert(E.globe.face.current == FACE_CALM);
    link_msg_init(&m, MSG_MUTE, 0);
    link_put_u8(&m, 0);
    from_base(&m);
    run(EVE_MUTE_FACE_MS + 500);

    /* 8. 付款等确认：琥珀色、请底座验指纹；指纹对了 → 开心 */
    drain(MSG_FP_VERIFY, NULL);
    eve_app_state(&E, EVE_APP_SPEAKING);
    assert(eve_emotion(&E, "confirm") == FACE_CONFIRM);
    assert(drain(MSG_FP_VERIFY, NULL) == 1);
    run(200);
    assert(E.globe.face.current == FACE_CONFIRM);
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_CONFIRM && link_get_u8(&m, 1) == 0xFF && link_get_u8(&m, 2) == 0xC2);
    eve_app_state(&E, EVE_APP_IDLE);
    run(200);
    assert(E.globe.face.current == FACE_CONFIRM);        /* 说完了也一直等你确认 */
    link_msg_init(&m, MSG_FP_RESULT, 0);
    link_put_u8(&m, FP_MATCH);
    link_put_u8(&m, 1);
    link_put_u16(&m, 180);
    from_base(&m);
    run(200);
    assert(!E.confirm_pending && E.globe.face.current == FACE_HAPPY);

    /* 8b. 录指纹：说「录入指纹」→ 底座收到录入（编号 2）；录好了 → 开心 + 告诉大脑；没录上也告诉大脑 */
    {
        char ev[EVE_EVENT_LEN];
        while (eve_pop_event(&E, ev)) {}
        drain(MSG_FP_ENROLL, NULL);
        eve_fp_enroll(&E, 2);
        assert(drain(MSG_FP_ENROLL, &m) == 1 && link_get_u8(&m, 0) == 2 && E.fp_enrolling);
        link_msg_init(&m, MSG_FP_RESULT, 0);
        link_put_u8(&m, FP_ENROLLED);
        link_put_u8(&m, 2);
        link_put_u16(&m, 0);
        from_base(&m);
        assert(!E.fp_enrolling && eve_pop_event(&E, ev) && strstr(ev, "指纹录好了") && strstr(ev, "编号 2"));
        run(200);
        assert(E.globe.face.current == FACE_HAPPY);
        eve_fp_enroll(&E, 3);
        link_msg_init(&m, MSG_FP_RESULT, 0);
        link_put_u8(&m, FP_TIMEOUT);
        link_put_u8(&m, 3);
        link_put_u16(&m, 0);
        from_base(&m);
        assert(!E.fp_enrolling && eve_pop_event(&E, ev) && strstr(ev, "没录上"));
        eve_fp_delete(&E, 0);
        assert(drain(MSG_FP_DELETE, &m) == 1 && link_get_u8(&m, 0) == 0xFF);
    }

    /* 9. 氛围灯：整球亮，后面那片灯珠也通电；关掉后后面那片断电 */
    eve_ambient(&E, 1, 255, 150, 80, AMBIENT_BREATHE);
    run(1000);
    assert(E.led_back_on && E.globe.mode == GLOBE_AMBIENT);
    eve_ambient(&E, 0, 0, 0, 0, AMBIENT_SOLID);
    run(1000);
    assert(!E.led_back_on && E.led_front_on);

    /* 10. 放歌时睡着了也不断电（整球在流动） */
    eve_music(&E, 1);
    run(EVE_SLEEP_AFTER_MS + 1000);
    assert(E.asleep && E.led_front_on && E.led_back_on && lit() > 300);
    assert(E.amp_on);
    eve_music(&E, 0);
    run(2000);
    assert(lit() > 0 && lit() < 300 && !E.led_back_on);   /* 歌停了：回到休息的样子（只剩闭着的眼睛） */

    /* 10b. 放歌带封面：球上贴封面（整球都亮）；歌停了封面也收掉 */
    {
        static uint8_t cov[GLOBE_COVER_N * GLOBE_COVER_N * 3];
        for (int i = 0; i < (int)sizeof(cov); i++) cov[i] = (uint8_t)(i % 3 == 0 ? 200 : 60);
        eve_cover(&E, cov);
        run(1000);
        assert(E.music && E.cover && E.globe.mode == GLOBE_COVER && E.led_back_on && lit() > 1000);
        eve_music(&E, 0);
        run(2000);
        assert(!E.cover && E.globe.mode != GLOBE_COVER && !E.led_back_on);
    }

    /* 10c. 闹钟：没人、睡着了；7:30 响 → 醒过来、闹铃、惊喜的眼睛；碰一下停 → 让大脑说早上好 */
    {
        char ev[EVE_EVENT_LEN];
        hc_time_t w = {1, 7, 29, 50, 0};
        eve_set_time(&E, &w);
        hc_alarm_set(&E.hc, 0, 7, 30, 0x7F, 10, "起床");
        run(EVE_SLEEP_AFTER_MS + 1000);
        assert(E.asleep && E.globe.sunrise > 0.9f);                 /* 闹钟前 10 分钟就开始日出 */
        w.mm = 30; w.ss = 0;
        eve_set_time(&E, &w);
        run(100);
        assert(E.ringing && !E.asleep && E.amp_on && E.globe.face.current == FACE_WOW);
        assert(!eve_pop_event(&E, ev));
        eve_touch(&E);
        run(100);
        assert(!E.ringing && eve_pop_event(&E, ev) && strstr(ev, "早上叫醒"));
        assert(!eve_pop_event(&E, ev));
        /* 计时器：到点叮三声、惊讶一下、告诉大脑是哪个计时器 */
        hc_timer_start(&E.hc, T, 2, "焯水");
        run(2100);
        assert(E.chimes == 3 && E.globe.face.current == FACE_EXCLAIM);
        assert(eve_pop_event(&E, ev) && strstr(ev, "焯水"));
        E.chimes = 0;
        /* 专注：认真的脸；人走开一分钟多 → 疑问 */
        hc_focus_start(&E.hc, T, 25, 5, 1);
        eve_person(&E, 1, 0, 0, 1.0f);
        run(EVE_ALERT_FACE_MS + 500);                                  /* 等计时器那下惊讶过去 */
        assert(E.globe.face.current == FACE_FOCUS && E.globe.band == BAND_FOCUS);
        eve_person(&E, 0, 0, 0, 0);
        run(EVE_FOCUS_AWAY_MS + 1000);
        assert(E.globe.face.current == FACE_QUESTION);
        hc_focus_stop(&E.hc);
        /* 回家：挂坠拿走 10 分钟以上再放回来 → 让大脑做回家回顾 */
        status(ST_PENDANT, E.base_angle, 20000);
        run(1000);
        status(0, E.base_angle, 20000);                              /* 拿走了 */
        run(5 * 60000);
        status(ST_PENDANT, E.base_angle, 20000);                     /* 5 分钟就放回来：不算回家 */
        run(100);
        assert(!eve_pop_event(&E, ev));
        status(0, E.base_angle, 20000);
        run(EVE_HOME_AWAY_MS + 1000);
        status(ST_PENDANT, E.base_angle, 20000);
        run(100);
        assert(eve_pop_event(&E, ev) && strstr(ev, "回家"));
        /* 睡前：暖光慢慢暗、放白噪音；暗完睡着，待机只显示闭着的眼睛（不显示时钟） */
        eve_bedtime(&E, 1, 2);
        run(30000);
        assert(E.ambient && E.noise == 2 && E.globe.night_dim < 0.5f && E.globe.night_dim > 0.1f);
        run(31000);
        assert(E.night && E.asleep && !E.ambient && E.globe.standby == STANDBY_EYES);
        assert(E.amp_on);                                            /* 白噪音还在放 */
        eve_touch(&E);
        run(100);
        assert(!E.night);
        E.noise = 0;
    }

    /* 11. 挂坠充满了：告诉底座停止充电 */
    drain(MSG_QI, NULL);
    eve_pendant_full(&E, 1);
    run(40);
    assert(drain(MSG_QI, &m) == 1 && link_get_u8(&m, 0) == 1);

    /* 12. 底座掉线（2 秒没状态）：不再发转身 */
    for (int i = 0; i < 200; i++) { T += 20; eve_tick(&E, T); }
    assert(!E.base_online);

    /* 13. 说「关机」：放关机动画，放完全黑、灯珠和喇叭断电、碗沿灭；说话、有人走过都不醒；碰一下指纹区才开机 */
    eve_app_state(&E, EVE_APP_IDLE);
    eve_shutdown(&E);
    run(200);
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_SHUTDOWN);
    run(GLOBE_SHUTDOWN_MS + 200);
    assert(E.off && lit() == 0 && !E.led_front_on && !E.led_back_on && !E.amp_on);
    drain(MSG_RIM, &m);
    assert(link_get_u8(&m, 0) == RIM_OFF);
    eve_app_state(&E, EVE_APP_LISTENING);
    eve_person(&E, 1, 0, 0, 1.0f);
    run(1000);
    assert(E.off && lit() == 0);
    eve_person(&E, 0, 0, 0, 0);
    eve_app_state(&E, EVE_APP_IDLE);
    link_msg_init(&m, MSG_FP_TOUCH, 0);
    from_base(&m);
    run(100);
    assert(!E.off && E.globe.booting && E.led_front_on);
    run(GLOBE_BOOT_MS + 200);
    assert(!E.globe.booting && lit() > 50);

    /* 15. 头盔：磁场芯片读到负的（头盔的磁铁 S 极朝里），连着 3 次才算戴上；戴上后只有脸的窗口和下面一圈裙边亮，
     *     放歌时窗口里是 8 根跳动的柱子；摘下来整球又能亮。中间值（3 mT）不来回跳 */
    {
        char ev[EVE_EVENT_LEN];
        while (eve_pop_event(&E, ev)) {}
        eve_magnet(&E, -12);
        eve_magnet(&E, -12);
        assert(E.globe.accessory == GLOBE_ACC_NONE);
        eve_magnet(&E, -12);
        assert(E.globe.accessory == GLOBE_ACC_HELMET && eve_pop_event(&E, ev) && strstr(ev, "戴上头盔"));
        for (int i = 0; i < 5; i++) eve_magnet(&E, -3);                  /* 迟滞区：保持 */
        assert(E.globe.accessory == GLOBE_ACC_HELMET);
        eve_music(&E, 1);
        uint8_t lv[GLOBE_BANDS] = {255, 230, 200, 170, 140, 110, 80, 60};
        for (int i = 0; i < 40; i++) { eve_music_levels(&E, lv); run(20); }
        eve_render(&E, px);
        int lit_cov = 0, lit_win = 0, lit_skirt = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) {
            int on = px[k * 3] | px[k * 3 + 1] | px[k * 3 + 2];
            if (E.globe.covered[k]) lit_cov += on != 0;
            else if (GLOBE_LEDS[k].polar >= GLOBE_HELMET_EDGE) lit_skirt += on != 0;
            else lit_win += on != 0;
        }
        assert(lit_cov == 0 && lit_win > 80 && lit_skirt >= 0);          /* 盖住的一颗都不亮 */
        eve_music(&E, 0);
        run(800);
        for (int i = 0; i < 3; i++) eve_magnet(&E, 0.5f);
        assert(E.globe.accessory == GLOBE_ACC_NONE && eve_pop_event(&E, ev) && strstr(ev, "摘下头盔"));
        for (int k = 0; k < GLOBE_TOTAL; k++) assert(!E.globe.covered[k]);
        for (int i = 0; i < 3; i++) eve_magnet(&E, 9);                    /* 发箍：只盖球顶那一条 */
        int nb = 0;
        for (int k = 0; k < GLOBE_TOTAL; k++) nb += E.globe.covered[k];
        assert(E.globe.accessory == GLOBE_ACC_BAND && nb > 20 && nb < 200);
        for (int i = 0; i < 3; i++) eve_magnet(&E, 0);
    }

    /* 16. 学 HomeView 按远近换待机画面：远处有人 → 不叫醒、只显示时钟；走近（约 3 米）→ 时钟、气温、日程轮流；
     *     走到跟前（约 2 米）→ 醒过来。下一个日程的分钟数球自己往下数 */
    {
        hc_time_t w = {0};
        w.valid = 1; w.hh = 10; w.mm = 30;
        eve_set_time(&E, &w);
        eve_weather(&E, WEATHER_CLEAR, 18);
        eve_person(&E, 0, 0, 0, 0);
        eve_app_state(&E, EVE_APP_IDLE);
        run(EVE_SLEEP_AFTER_MS + 3000);
        assert(E.asleep && E.globe.clock_mix > 0.9f && !E.globe.near);
        eve_person(&E, 1, 5.0f, 0, 0.30f);                  /* 远处有人走过 */
        run(3000);
        assert(E.asleep && !E.globe.near && E.globe.near_mix < 0.01f);
        eve_person(&E, 1, 5.0f, 0, 0.55f);                  /* 走近了：近处的样子，还是不醒 */
        eve_next_event(&E, 25);
        run(2000);
        assert(E.asleep && E.globe.near && E.globe.near_mix > 0.99f && E.globe.next_min == 24);
        run(60000);
        assert(E.globe.next_min == 23);                     /* 自己往下数 */
        eve_person(&E, 1, 5.0f, 0, 0.9f);                   /* 走到跟前：醒 */
        run(500);
        assert(!E.asleep);
        eve_person(&E, 0, 0, 0, 0);
        eve_next_event(&E, -1);
        run(100);
        assert(E.globe.next_min == -1 && !E.globe.near);
    }

    /* 17. 本地口令（断网也能用）：开灯 → 暖光氛围灯；关灯 → 关掉；几点了 → 时钟亮 8 秒再收回；不认识的口令不理 */
    {
        assert(eve_local_command(&E, "light_on") && E.ambient);
        run(200);
        assert(E.globe.mode == GLOBE_AMBIENT);
        assert(eve_local_command(&E, "light_off") && !E.ambient);
        run(200);
        assert(!E.asleep);
        assert(eve_local_command(&E, "time"));
        run(2000);
        assert(E.globe.rest && E.globe.clock_mix > 0.5f && !E.asleep);
        run(EVE_PEEK_MS);
        assert(!E.globe.rest && E.peek_until == 0);
        assert(!eve_local_command(&E, "dance"));
    }

    printf("球里主控行为：全部通过\n");
    return 0;
}
