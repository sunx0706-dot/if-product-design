# 在电脑上测试球里主控的行为：make test
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror -I../face -I../link
SRC = sphere_logic.c ../face/globe.c ../face/face_engine.c ../link/link.c

test: test_sphere test_doa test_person
	./test_sphere
	./test_doa
	./test_person

test_sphere: test_sphere.c $(SRC) sphere_logic.h ../face/globe.h ../face/face_engine.h ../face/face_data.h ../link/link.h
	$(CC) $(CFLAGS) -o $@ test_sphere.c $(SRC) -lm

test_doa: test_doa.c doa.c doa.h
	$(CC) $(CFLAGS) -o $@ test_doa.c doa.c -lm

test_person: test_person.c person_track.c person_track.h
	$(CC) $(CFLAGS) -o $@ test_person.c person_track.c -lm

clean:
	rm -f test_sphere test_doa test_person

.PHONY: test clean
