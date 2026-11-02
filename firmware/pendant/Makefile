# 在电脑上测试挂坠的行为：make test。改了小表情或灯板后先跑 python3 ../../tools/gen_pendant_fw.py
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror -I../face

test: test_pendant
	./test_pendant

test_pendant: test_pendant.c pendant_logic.c pendant_logic.h pendant_data.h
	$(CC) $(CFLAGS) -o $@ test_pendant.c pendant_logic.c -lm

clean:
	rm -f test_pendant

.PHONY: test clean
