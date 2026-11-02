# 在电脑上测试表情引擎和球面层：make test；生成网页预览数据：make preview
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror
SRC = face_engine.c globe.c pixel_scene.c
DEPS = $(SRC) face_engine.h face_data.h globe.h globe_map.h pixel_scene.h

test: test_face test_globe face_dump scene_dump
	mkdir -p preview && ./test_face && ./test_globe && node test_face_js.mjs && python3 test_scene.py

scene_dump: scene_dump.c pixel_scene.c pixel_scene.h
	$(CC) $(CFLAGS) -o $@ scene_dump.c pixel_scene.c -lm

face_dump: face_dump.c face_engine.c face_engine.h face_data.h
	$(CC) $(CFLAGS) -o $@ face_dump.c face_engine.c -lm

test_face: test_face.c face_ref.h $(DEPS)
	$(CC) $(CFLAGS) -o $@ test_face.c face_engine.c -lm

test_globe: test_globe.c $(DEPS)
	$(CC) $(CFLAGS) -o $@ test_globe.c $(SRC) -lm

globe_preview: globe_preview.c $(DEPS)
	$(CC) $(CFLAGS) -o $@ globe_preview.c $(SRC) -lm

preview: globe_preview
	mkdir -p preview && ./globe_preview

clean:
	rm -rf test_face test_globe globe_preview face_dump scene_dump preview

.PHONY: test preview clean
