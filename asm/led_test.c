/* led_test.c - Assembly fonksiyonlarini Python olmadan dener.
 * Derle ve calistir:  make test
 * Yesil LED + 1 bip, sonra kirmizi LED + 3 bip olmalidir. */
#include <stdio.h>

int  gpio_init(void);
int  gpio_out(int pin);
void gpio_set(int pin);
void gpio_clr(int pin);
void delay_ms(int ms);
void signal(int led, int buzzer, int count, int on_ms, int off_ms);

#define YESIL  17
#define KIRMIZI 27
#define BUZZER 22

int main(void) {
    if (gpio_init() != 0) {
        printf("HATA: /dev/gpiomem acilamadi. (gpio grubunda misin?)\n");
        return 1;
    }
    gpio_out(YESIL); gpio_out(KIRMIZI); gpio_out(BUZZER);
    printf("Yesil LED + 1 uzun bip...\n");
    signal(YESIL, BUZZER, 1, 400, 0);
    delay_ms(1000);
    printf("Kirmizi LED + 3 kisa bip...\n");
    signal(KIRMIZI, BUZZER, 3, 120, 100);
    printf("Bitti. Ikisi de calistiysa donanim hazir!\n");
    return 0;
}
