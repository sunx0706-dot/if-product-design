# 在电脑上测试通信协议：make test
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror

test: test_link
	./test_link

test_link: test_link.c link.c link.h
	$(CC) $(CFLAGS) -o $@ test_link.c link.c

clean:
	rm -f test_link

.PHONY: test clean
