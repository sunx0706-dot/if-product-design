#!/bin/sh
# 把共用的 C 代码复制进 Arduino 工程（Arduino 只编译工程文件夹里的文件）
cd "$(dirname "$0")"
cp ../base_logic.c ../base_logic.h ../../link/link.c ../../link/link.h .
