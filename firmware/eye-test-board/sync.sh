#!/bin/sh
# 把表情引擎和表情数据从 firmware/face/ 复制进来（Arduino 要求源文件在同一个文件夹里）
cd "$(dirname "$0")" && cp ../face/face_engine.h ../face/face_engine.c ../face/face_data.h .
