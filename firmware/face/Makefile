# 在电脑上测试表情引擎和球面层：make test；生成网页预览数据：make preview
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror
SRC = face_engine.c globe.c
DEPS = $(SRC) face_engine.h face_data.h globe.h globe_map.h

test: test_face test_globe
	mkdir -p preview && ./test_face && ./test_globe

test_face: test_face.c $(DEPS)
	$(CC) $(CFLAGS) -o $@ test_face.c face_engine.c

test_globe: test_globe.c $(DEPS)
	$(CC) $(CFLAGS) -o $@ test_globe.c $(SRC) -lm

globe_preview: globe_preview.c $(DEPS)
	$(CC) $(CFLAGS) -o $@ globe_preview.c $(SRC) -lm

preview: globe_preview
	mkdir -p preview && ./globe_preview

clean:
	rm -rf test_face test_globe globe_preview preview

.PHONY: test preview clean
