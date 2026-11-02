#!/bin/sh
# 把伊芙挂坠装进小智固件（xiaozhi-esp32）：
#   sh install.sh /path/to/xiaozhi-esp32
# 复制板级文件和挂坠的行为逻辑、和大脑通信的代码，在 Kconfig 里加「伊芙挂坠」选项、CMakeLists 里登记目录，
# 加上 USB 耳机（usb_host_uac）和 LED 灯带（led_strip）两个乐鑫组件。重复运行没关系。
set -e
XZ="$1"
[ -d "$XZ/main/boards" ] || { echo "用法：sh install.sh /path/to/xiaozhi-esp32"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
FW="$HERE/../.."
DST="$XZ/main/boards/eve/eve-pendant"
mkdir -p "$DST"
cp "$HERE"/eve-pendant/* "$DST"/
cp "$FW"/pendant/pendant_logic.c "$FW"/pendant/pendant_logic.h "$FW"/pendant/pendant_data.h "$DST"/
cp "$FW"/face/pixel_scene.c "$FW"/face/pixel_scene.h "$DST"/
cp "$FW"/link/eve_cloud.cc "$FW"/link/eve_cloud.h "$DST"/

K="$XZ/main/Kconfig.projbuild"
if ! grep -q BOARD_TYPE_EVE_PENDANT "$K"; then
  awk '{print} /config BOARD_TYPE_ESP32_S3_BOX$/ {f=1} f && /depends on IDF_TARGET_ESP32S3/ {print "    config BOARD_TYPE_EVE_PENDANT\n        bool \"Eve pendant board (伊芙挂坠)\"\n        depends on IDF_TARGET_ESP32S3"; f=0}' "$K" > "$K.new" && mv "$K.new" "$K"
fi
C="$XZ/main/CMakeLists.txt"
if ! grep -q BOARD_TYPE_EVE_PENDANT "$C"; then
  awk '{print} /set\(BOARD_DIR "espressif\/esp32-s3-box"\)/ {print "elseif(CONFIG_BOARD_TYPE_EVE_PENDANT)\n    set(BOARD_DIR \"eve/eve-pendant\")"}' "$C" > "$C.new" && mv "$C.new" "$C"
fi
Y="$XZ/main/idf_component.yml"
for dep in "espressif/usb_host_uac:\n    version: ^1.0.0\n    rules:\n    - if: target in [esp32s3]" "espressif/led_strip: ^3.0.0"; do
  name=$(printf "%s" "$dep" | head -c 40 | cut -d: -f1)
  if ! grep -q "$name" "$Y"; then
    awk -v d="  $dep" '{print} /^dependencies:/ && !x {print d; x=1}' "$Y" > "$Y.new" && mv "$Y.new" "$Y"
  fi
done
echo "装好了：$DST"
echo "接着：cd $XZ && idf.py set-target esp32s3 && idf.py menuconfig（Xiaozhi Assistant → Board Type → 伊芙挂坠）&& idf.py build"
