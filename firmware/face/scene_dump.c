/* 给 test_scene.py 用：每行读「十六进制描述 网格大小 毫秒」，输出这一帧每格的 RGB（空格隔开） */
#include <stdio.h>
#include <string.h>
#include "pixel_scene.h"

int main(void) {
    static char hex[PXS_MAX_BYTES * 2 + 2];
    static uint8_t data[PXS_MAX_BYTES], out[32 * 32 * 3];
    int n;
    unsigned long t;
    while (scanf("%2050s %d %lu", hex, &n, &t) == 3) {
        int len = (int)strlen(hex) / 2;
        for (int i = 0; i < len; i++) sscanf(hex + 2 * i, "%2hhx", &data[i]);
        pxs_t s;
        if (pxs_load(&s, data, len) != 0) { printf("bad\n"); continue; }
        pxs_tick(&s, (uint32_t)t);
        pxs_render(&s, n, out);
        for (int i = 0; i < n * n * 3; i++) printf(i ? " %d" : "%d", out[i]);
        printf("\n");
    }
    return 0;
}
