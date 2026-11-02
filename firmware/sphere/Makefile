# 在电脑上测试球里主控的行为：make test
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Werror -I../face -I../link
SRC = sphere_logic.c home_clock.c ../face/globe.c ../face/face_engine.c ../face/pixel_scene.c ../link/link.c

test: test_sphere test_doa test_person test_clock test_sounds
	./test_sphere
	./test_doa
	./test_person
	./test_clock
	./test_sounds

test_sphere: test_sphere.c $(SRC) sphere_logic.h ../face/globe.h ../face/pixel_scene.h ../face/face_engine.h ../face/face_data.h ../link/link.h
	$(CC) $(CFLAGS) -o $@ test_sphere.c $(SRC) -lm

test_clock: test_clock.c home_clock.c home_clock.h
	$(CC) $(CFLAGS) -o $@ test_clock.c home_clock.c

test_sounds: test_sounds.c eve_sounds.c eve_sounds.h
	$(CC) $(CFLAGS) -o $@ test_sounds.c eve_sounds.c -lm

test_doa: test_doa.c doa.c doa.h
	$(CC) $(CFLAGS) -o $@ test_doa.c doa.c -lm

test_person: test_person.c person_track.c person_track.h
	$(CC) $(CFLAGS) -o $@ test_person.c person_track.c -lm

clean:
	rm -f test_sphere test_doa test_person test_clock test_sounds

.PHONY: test clean
