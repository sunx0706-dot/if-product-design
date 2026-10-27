# 在电脑上测试表情引擎：make test
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror

test: test_face
	mkdir -p preview && ./test_face

test_face: test_face.c face_engine.c face_engine.h face_data.h
	$(CC) $(CFLAGS) -o $@ test_face.c face_engine.c

clean:
	rm -rf test_face preview

.PHONY: test clean
