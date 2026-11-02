#!/bin/sh
# 把伊芙的板子装进小智固件（xiaozhi-esp32）：
#   sh install.sh /path/to/xiaozhi-esp32
# 做这几件事：复制板级文件和伊芙的共用代码（表情、球面、行为、声源方向、找人、底座协议、闹钟计时器、声音）、在 Kconfig 里加「伊芙球内主板」选项、
# 在 CMakeLists 里登记目录、加上人形检测模型（esp-dl pedestrian_detect）、让摄像头类能被继承（取帧给找人用）。
# 重复运行没关系（会覆盖旧文件、不会重复登记）。
set -e
XZ="$1"
[ -d "$XZ/main/boards" ] || { echo "用法：sh install.sh /path/to/xiaozhi-esp32"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
FW="$HERE/../.."
DST="$XZ/main/boards/eve/eve-sphere"
mkdir -p "$DST"
cp "$HERE"/eve-sphere/* "$DST"/
cp "$FW"/sphere/sphere_logic.c "$FW"/sphere/sphere_logic.h "$FW"/sphere/doa.c "$FW"/sphere/doa.h \
   "$FW"/sphere/person_track.c "$FW"/sphere/person_track.h "$FW"/sphere/home_clock.c "$FW"/sphere/home_clock.h \
   "$FW"/sphere/eve_sounds.c "$FW"/sphere/eve_sounds.h "$DST"/
cp "$FW"/face/globe.c "$FW"/face/globe.h "$FW"/face/globe_map.h "$FW"/face/face_engine.c "$FW"/face/face_engine.h "$FW"/face/face_data.h \
   "$FW"/face/pixel_scene.c "$FW"/face/pixel_scene.h "$DST"/
cp "$FW"/link/link.c "$FW"/link/link.h "$FW"/link/eve_cloud.cc "$FW"/link/eve_cloud.h "$DST"/

K="$XZ/main/Kconfig.projbuild"
if ! grep -q BOARD_TYPE_EVE_SPHERE "$K"; then
  # 加在乐鑫 P4 开发板那一项后面
  awk '{print} /config BOARD_TYPE_ESP32_P4_FUNCTION_EV_BOARD/ {f=1} f && /depends on IDF_TARGET_ESP32P4/ {print "    config BOARD_TYPE_EVE_SPHERE\n        bool \"Eve sphere board (伊芙球内主板)\"\n        depends on IDF_TARGET_ESP32P4"; f=0}' "$K" > "$K.new" && mv "$K.new" "$K"
fi
C="$XZ/main/CMakeLists.txt"
if ! grep -q BOARD_TYPE_EVE_SPHERE "$C"; then
  awk '{print} /set\(BOARD_DIR "espressif\/esp32-p4-function-ev-board"\)/ {print "elseif(CONFIG_BOARD_TYPE_EVE_SPHERE)\n    set(BOARD_DIR \"eve/eve-sphere\")"}' "$C" > "$C.new" && mv "$C.new" "$C"
fi
Y="$XZ/main/idf_component.yml"
if ! grep -q "espressif/pedestrian_detect" "$Y"; then
  # 加在 dependencies: 下面第一行（只给 P4 用）
  awk '{print} /^dependencies:/ && !d {print "  espressif/pedestrian_detect:\n    version: ^0.3.0\n    rules:\n    - if: target in [esp32p4]"; d=1}' "$Y" > "$Y.new" && mv "$Y.new" "$Y"
fi
V="$XZ/main/boards/common/esp_video.h"
# EspVideo 的成员改成 protected：伊芙的 EveVideo 要从同一个摄像头取帧给找人用（只改这一处，别的不动）
if grep -q "^class EspVideo : public Camera {" "$V"; then
  awk '{ if (prev ~ /^class EspVideo : public Camera \{/ && $0 ~ /^private:/) print "protected:"; else print; prev=$0 }' "$V" > "$V.new" && mv "$V.new" "$V"
fi
echo "装好了：$DST"
echo "接着：cd $XZ && idf.py set-target esp32p4 && idf.py menuconfig（Xiaozhi Assistant → Board Type → 伊芙球内主板）&& idf.py build"
