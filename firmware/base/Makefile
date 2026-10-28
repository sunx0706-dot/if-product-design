# 在电脑上测试底座逻辑：make test
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror -I../link

test: test_base
	./test_base

test_base: test_base.c base_logic.c base_logic.h ../link/link.c ../link/link.h
	$(CC) $(CFLAGS) -o $@ test_base.c base_logic.c ../link/link.c -lm

clean:
	rm -f test_base

.PHONY: test clean
