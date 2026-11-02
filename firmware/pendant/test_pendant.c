/* 在电脑上测试挂坠的行为：make test */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "pendant_logic.h"

static pd_t P;
static uint32_t T = 1;
static uint8_t px[PD_TOTAL * 3];

static void run(uint32_t ms) { for (uint32_t t = 0; t < ms; t += 20) { T += 20; pd_tick(&P, T); } }
static int lit_ring(void) { pd_render(&P, px); int n = 0; for (int i = 0; i < PD_RING; i++) n += (px[i * 3] | px[i * 3 + 1] | px[i * 3 + 2]) != 0; return n; }
static int lit_face(void) { pd_render(&P, px); int n = 0; for (int i = PD_RING; i < PD_TOTAL; i++) n += (px[i * 3] | px[i * 3 + 1] | px[i * 3 + 2]) != 0; return n; }
static int ring_at(float deg) {               /* 离 deg 最近那颗灯亮不亮 */
    pd_render(&P, px);
    int best = 0; float bd = 999;
    for (int i = 0; i < PD_RING; i++) { float d = PD_RING_DEG[i] - deg; d = d < 0 ? -d : d; if (d > 180) d = 360 - d; if (d < bd) { bd = d; best = i; } }
    return px[best * 3] + px[best * 3 + 1] + px[best * 3 + 2];
}

int main(void) {
    char ev[PD_EVENT_LEN];
    assert(PD_RING == 23 && PD_MATRIX == 213);
    pd_init(&P);
    pd_app_state(&P, PD_APP_IDLE);
    run(100);
    assert(P.led_on && lit_face() > 10);                    /* 刚开机亮一会儿 */
    run(PD_SCREEN_MS);
    assert(!P.led_on && lit_face() == 0);                   /* 没人碰：熄屏省电 */
    pd_moved(&P);                                           /* 拿起来 */
    run(100);
    assert(P.led_on && lit_face() > 10);
    /* 表情：46 个大脑表情 → 4 个小表情 */
    assert(strcmp(PD_FACE_DATA[pd_emotion(&P, "laugh")].name, "happy") == 0);
    assert(strcmp(PD_FACE_DATA[pd_emotion(&P, "yawn")].name, "sleepy") == 0);
    assert(strcmp(PD_FACE_DATA[pd_emotion(&P, "wow")].name, "surprised") == 0);
    assert(strcmp(PD_FACE_DATA[pd_emotion(&P, "thinking")].name, "calm") == 0);
    /* 在听：灯圈一段光绕着转；喇叭开 */
    pd_app_state(&P, PD_APP_LISTENING);
    run(100);
    int r = lit_ring();
    assert(r > 0 && P.amp_on);
    pd_app_state(&P, PD_APP_IDLE);
    /* 通知：微信绿闪 + 震一下 */
    pd_notification(&P, "微信");
    assert(pd_pop_vib(&P) == PD_VIB_TAP);
    run(40);
    pd_render(&P, px);
    assert(px[1] > px[0] && px[1] > px[2]);
    /* 导航：往左 → 左边亮、右边不亮，不震（语音报路） */
    run(PD_NOTIF_MS);
    pd_nav(&P, PD_NAV_LEFT);
    assert(pd_pop_vib(&P) == PD_VIB_NONE);                  /* 导航不震，只念出来、灯圈亮那一边 */
    run(40);
    assert(ring_at(180) > 0 && ring_at(0) == 0);
    uint16_t on, off;
    assert(pd_vib_step(PD_VIB_ALERT, 0, &on, &off) && on == 500 && pd_vib_step(PD_VIB_ALERT, 2, &on, &off) && off == 0);
    assert(!pd_vib_step(PD_VIB_ALERT, 3, &on, &off));
    run(PD_NAV_MS);
    /* 手机落下了：戴着走动，手机蓝牙断开 20 秒 → 红圈 + 长震 + 告诉大脑；按一下知道了 */
    pd_phone_link(&P, 1);
    pd_moved(&P);
    pd_phone_link(&P, 0);
    run(PD_PHONE_LOST_MS - 1000);
    assert(!P.left_behind);
    run(2000);
    assert(P.left_behind && pd_pop_vib(&P) == PD_VIB_ALERT && pd_pop_event(&P, ev) && strstr(ev, "手机落下了"));
    pd_button(&P, PD_BTN_SHORT);
    assert(!P.left_behind);
    /* 放在桌上不动时手机断开（比如人走开了）：不提醒 */
    pd_phone_link(&P, 1);
    run(PD_WORN_MS + 1000);
    pd_phone_link(&P, 0);
    run(PD_PHONE_LOST_MS + 1000);
    assert(!P.left_behind && !pd_pop_event(&P, ev));
    /* 夜归陪伴：每 5 分钟轻轻问一下，按键 = 好；不回应 → 告诉大脑 */
    pd_walk(&P, 1, 5);
    run(5 * 60000);
    assert(P.walk_ask_until && pd_pop_vib(&P) == PD_VIB_CHECKIN);
    pd_button(&P, PD_BTN_SHORT);
    assert(!P.walk_ask_until && !pd_pop_event(&P, ev));
    run(5 * 60000 + PD_WALK_ANSWER_MS + 100);
    assert(pd_pop_event(&P, ev) && strstr(ev, "夜归没回应") && pd_pop_vib(&P) == PD_VIB_ALERT);
    pd_walk(&P, 0, 0);
    /* 耳机：插上 → 给耳机供电、声音走耳机、喇叭关；USB 口上的电不算充电 */
    pd_earphone(&P, 1);
    pd_power(&P, 1, 0, 0, 80);
    pd_app_state(&P, PD_APP_SPEAKING);
    run(100);
    assert(P.otg_en && P.to_earphone && !P.amp_on && P.led_on && !P.usb);
    pd_earphone(&P, 0);
    pd_app_state(&P, PD_APP_IDLE);
    /* 充电：小电池；充满：闭眼盖被子，很暗 */
    pd_power(&P, 0, 1, 0, 60);
    run(PD_SCREEN_MS + 100);
    int charging = lit_face();
    assert(P.led_on && charging > 20 && lit_ring() == 0);
    pd_power(&P, 0, 1, 1, 100);
    run(100);
    pd_render(&P, px);
    int mx = 0;
    for (int i = PD_RING * 3; i < PD_TOTAL * 3; i++) if (px[i] > mx) mx = px[i];
    assert(lit_face() > 20 && mx < 80);
    /* 电量低：震两下提醒一次，灯圈下面一点红 */
    pd_power(&P, 0, 0, 0, 8);
    run(100);
    assert(pd_pop_vib(&P) == PD_VIB_DOUBLE);
    run(100);
    assert(pd_pop_vib(&P) == PD_VIB_NONE);
    pd_moved(&P);
    run(40);
    assert(ring_at(270) > 0);
    /* 挂坠忘带了：挂坠在底座上，手机走远一分钟 → 告诉大脑（不震，旁边没人） */
    while (pd_pop_event(&P, ev)) {}                         /* 上面充电那段手机一直没连着，已经报过一次了 */
    pd_power(&P, 0, 1, 0, 80);
    pd_phone_link(&P, 1);
    run(100);
    pd_phone_link(&P, 0);
    run(PD_FORGOT_MS - 1000);
    assert(!pd_pop_event(&P, ev));
    run(2000);
    assert(pd_pop_event(&P, ev) && strstr(ev, "挂坠忘带了") && !P.left_behind);
    /* 画给你看：5 秒的绿色倒计时方块。拿着走（没在底座上）也一直亮着；到点震两下 */
    {
        static const uint8_t SC[] = {'P', 1, 1, 0, 0, 0, 5, 0, 1,
                                     6, 0, 255, 0, 0, 100, 0, 0, 0, 7, 0, 0, 250, 250, 0, 250, 250};
        uint8_t px[PD_TOTAL * 3];
        pd_power(&P, 0, 0, 0, 80);
        pd_app_state(&P, PD_APP_IDLE);
        run(PD_SCREEN_MS * 3);
        assert(pd_scene(&P, SC, 3) == -1);
        assert(pd_scene(&P, SC, sizeof(SC)) == 0);
        run(3000);                                         /* 亮屏本来 8 秒就灭；这里 3 秒还在画 */
        pd_render(&P, px);
        int green = 0;
        for (int i = 0; i < PD_MATRIX; i++) green += px[(PD_RING + i) * 3 + 1] > 50 && px[(PD_RING + i) * 3] < 20;
        assert(P.led_on && green > 100);
        pd_pop_vib(&P);
        run(2500);
        assert(!P.pic.active && pd_pop_vib(&P) == PD_VIB_DOUBLE);
    }
    printf("挂坠行为：全部通过\n");
    return 0;
}
