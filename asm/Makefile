# Raspberry Pi uzerinde: make        -> libgpioasm.so uretir
#                        make test   -> LED/buzzer deneme programi
CC ?= gcc

libgpioasm.so: gpio_asm.S
	$(CC) -shared -fPIC -Wl,-z,noexecstack -o $@ $<

led_test: led_test.c gpio_asm.S
	$(CC) -o $@ led_test.c gpio_asm.S

test: led_test
	./led_test

clean:
	rm -f libgpioasm.so led_test
