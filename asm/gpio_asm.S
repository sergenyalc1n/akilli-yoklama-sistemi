@ =====================================================================
@  gpio_asm.S  -  LED ve buzzer'i suren ARM assembly kodu
@  Hedef : Raspberry Pi 2 Model B (BCM2836, Cortex-A7)
@          32-bit Raspberry Pi OS (ARMv7-A, "ARM" komut seti)
@  Yontem: /dev/gpiomem dosyasini acip GPIO yazmaclarini bellege
@          esliyoruz (mmap2). Sonra yazmaclara dogrudan yaziyoruz.
@          (Pi 2'de GPIO'nun fiziksel adresi 0x3F200000'dir;
@           /dev/gpiomem bize tam bu 4 KB'lik bolgeyi verir.)
@
@  Python bu fonksiyonlari ctypes ile cagirir (hardware.py).
@  C'deki karsiliklari:
@     int  gpio_init(void);                 // 0 = tamam, -1 = hata
@     int  gpio_out(int pin);               // pini cikis yap
@     void gpio_set(int pin);               // pini 1 yap (3.3V)
@     void gpio_clr(int pin);               // pini 0 yap (0V)
@     void delay_ms(int ms);                // ms kadar bekle
@     void signal(int led, int buzzer, int count, int on_ms, int off_ms);
@
@  ARM (32-bit) cagri kurali: 1.-4. arguman r0-r3, 5. arguman yiginda.
@  Donus degeri r0. r4-r11 korunmali (fonksiyon bozarsa geri koymali).
@  Linux sistem cagrisi: numara r7'ye, argumanlar r0..r5'e, "svc #0".
@ =====================================================================

        .arch   armv7-a                 @ Cortex-A7 = ARMv7-A
        .arm                            @ 32-bit ARM komutlari (Thumb degil)
        .syntax unified

        .equ SYS_OPEN,        5         @ open(yol, bayrak)
        .equ SYS_CLOSE,       6         @ close(fd)
        .equ SYS_NANOSLEEP, 162         @ nanosleep(&zaman, NULL)
        .equ SYS_MMAP2,     192         @ mmap2(adres, boy, koruma, tur, fd, sayfa)

        .equ GPSET0,  0x1C              @ bu adrese 1 yazilan bit -> pin 1 olur
        .equ GPCLR0,  0x28              @ bu adrese 1 yazilan bit -> pin 0 olur
        .equ LED_HOLD_MS, 600           @ sesten sonra LED biraz daha yansin

@ ---------------------------------------------------------------------
@ Paylasimli kutuphanede (.so) degiskenin adresi sabit degildir.
@ Bu yuzden adresi "PC'ye gore" hesapliyoruz:
@   adres = PC + (degisken - buradaki_PC)
@ ARM'da PC, okunan komutun 8 bayt ilerisini gosterir (+8).
@ ---------------------------------------------------------------------
        .macro  ADDR reg, sym           @ reg = &sym
        ldr     \reg, 98f
97:     add     \reg, pc, \reg
        b       99f
98:     .word   \sym - (97b + 8)
99:
        .endm

        .macro  LOAD_BASE reg           @ reg = gpio_base (eslenen adres)
        ADDR    \reg, gpio_base
        ldr     \reg, [\reg]
        .endm

@ ---------------------------------------------------------------------
        .section .rodata
devpath: .asciz "/dev/gpiomem"

        .bss
        .align 2
gpio_base: .skip 4                      @ mmap'in verdigi adres burada durur

@ ---------------------------------------------------------------------
        .text
        .global gpio_init
        .global gpio_out
        .global gpio_set
        .global gpio_clr
        .global delay_ms
        .global signal
        .type gpio_init, %function
        .type gpio_out,  %function
        .type gpio_set,  %function
        .type gpio_clr,  %function
        .type delay_ms,  %function
        .type signal,    %function

@ ---------------------------------------------------------------------
@ int gpio_init(void)
@ 1) fd = open("/dev/gpiomem", O_RDWR|O_SYNC)
@ 2) adres = mmap2(0, 4096, OKU|YAZ, PAYLASIMLI, fd, 0)
@ 3) close(fd)   (esleme acik kalir)
@ 4) adresi gpio_base'e kaydet
@ ---------------------------------------------------------------------
gpio_init:
        push    {r4, r5, r7, lr}        @ kullanacagimiz korumali yazmaclari sakla
        ADDR    r0, devpath             @ r0 = "/dev/gpiomem" yazisinin adresi
        movw    r1, #0x1002             @ O_RDWR (2) | O_SYNC (0x101000)
        movt    r1, #0x0010             @   -> r1 = 0x00101002
        mov     r2, #0
        mov     r7, #SYS_OPEN
        svc     #0                      @ cekirdege git, sonuc r0'da
        cmp     r0, #0
        blt     init_fail               @ negatifse dosya acilamadi
        mov     r4, r0                  @ r4 = fd (mmap2'nin 5. argumani da r4)

        mov     r0, #0                  @ adres: cekirdek secsin
        mov     r1, #4096               @ boy: 4 KB (GPIO yazmaclari)
        mov     r2, #3                  @ PROT_READ | PROT_WRITE
        mov     r3, #1                  @ MAP_SHARED
        mov     r5, #0                  @ ofset: 0. sayfa
        mov     r7, #SYS_MMAP2
        svc     #0
        mov     r5, r0                  @ r5 = eslenen adres (ya da hata kodu)

        mov     r0, r4                  @ dosyayi kapat
        mov     r7, #SYS_CLOSE
        svc     #0

        cmn     r5, #4096               @ r5 >= 0xFFFFF000 ise (yani -4096..-1)
        bhs     init_fail               @   mmap hata verdi
        ADDR    r1, gpio_base
        str     r5, [r1]                @ gpio_base = adres
        mov     r0, #0                  @ basarili
        pop     {r4, r5, r7, pc}        @ yazmaclari geri al ve don
init_fail:
        mvn     r0, #0                  @ r0 = ~0 = -1
        pop     {r4, r5, r7, pc}

@ ---------------------------------------------------------------------
@ int gpio_out(int pin)   ->  GPFSEL[pin/10] icindeki 3 biti 001 yap
@ Her GPFSEL yazmaci 10 pini yonetir, her pine 3 bit duser.
@ (Bolme icin tekrarli cikarma kullaniyoruz: pin en fazla 53.)
@ ---------------------------------------------------------------------
gpio_out:
        push    {r4, lr}
        LOAD_BASE r1                    @ r1 = taban adres
        cmp     r1, #0
        beq     out_fail                @ gpio_init cagrilmamis
        mov     r2, #0                  @ r2 = pin / 10 (hangi yazmac)
div10:  cmp     r0, #10
        blo     div_done                @ r0 < 10 ise bitti, r0 = kalan
        sub     r0, r0, #10
        add     r2, r2, #1
        b       div10
div_done:
        add     r3, r0, r0, lsl #1      @ r3 = kalan * 3 (bit kaydirma)
        ldr     r4, [r1, r2, lsl #2]    @ r4 = GPFSEL[r2]  (adres = taban + r2*4)
        mov     r12, #7                 @ 0b111
        bic     r4, r4, r12, lsl r3     @ o pinin 3 bitini sifirla
        mov     r12, #1                 @ 0b001 = CIKIS
        orr     r4, r4, r12, lsl r3     @ 001 yaz
        str     r4, [r1, r2, lsl #2]    @ yazmaca geri koy
        dsb                             @ yazma donanima ulassin
        mov     r0, #0
        pop     {r4, pc}
out_fail:
        mvn     r0, #0
        pop     {r4, pc}

@ ---------------------------------------------------------------------
@ void gpio_set(int pin)  ->  GPSET0 = (1 << pin)   (pin 0..31)
@ ---------------------------------------------------------------------
gpio_set:
        LOAD_BASE r1
        cmp     r1, #0
        bxeq    lr                      @ hazir degilse hicbir sey yapma
        mov     r2, #1
        lsl     r2, r2, r0              @ sadece o pinin biti 1
        str     r2, [r1, #GPSET0]
        dsb
        bx      lr

@ ---------------------------------------------------------------------
@ void gpio_clr(int pin)  ->  GPCLR0 = (1 << pin)
@ ---------------------------------------------------------------------
gpio_clr:
        LOAD_BASE r1
        cmp     r1, #0
        bxeq    lr
        mov     r2, #1
        lsl     r2, r2, r0
        str     r2, [r1, #GPCLR0]
        dsb
        bx      lr

@ ---------------------------------------------------------------------
@ void delay_ms(int ms)  ->  nanosleep({ms/1000 sn, (ms%1000)*1e6 ns})
@ ---------------------------------------------------------------------
delay_ms:
        push    {r7, lr}
        sub     sp, sp, #8              @ yigitta 8 bayt yer ac (timespec)
        mov     r1, #0                  @ r1 = saniye
sec_loop:
        cmp     r0, #1000
        blo     sec_done
        sub     r0, r0, #1000
        add     r1, r1, #1
        b       sec_loop
sec_done:
        movw    r2, #0x4240             @ r2 = 1.000.000 (0x000F4240)
        movt    r2, #0x000F
        mul     r0, r0, r2              @ r0 = kalan ms * 1e6 = nanosaniye
        str     r1, [sp]                @ timespec.tv_sec
        str     r0, [sp, #4]            @ timespec.tv_nsec
        mov     r0, sp
        mov     r1, #0
        mov     r7, #SYS_NANOSLEEP
        svc     #0
        add     sp, sp, #8              @ yigiti eski haline getir
        pop     {r7, pc}

@ ---------------------------------------------------------------------
@ void signal(int led, int buzzer, int count, int on_ms, int off_ms)
@ LED'i yak, buzzer'i 'count' kez 'on_ms' ac / 'off_ms' kapat,
@ LED_HOLD_MS bekle, LED'i sondur.
@   Basarili: signal(17, 22, 1, 400, 0)   -> yesil + 1 uzun bip
@   Hatali  : signal(27, 22, 3, 120, 100) -> kirmizi + 3 kisa bip
@ 5. arguman (off_ms) yazmaca sigmadigi icin yigitta gelir.
@ ---------------------------------------------------------------------
signal:
        push    {r4-r8, r10, r11, lr}   @ 8 yazmac = 32 bayt (8'in kati olmali)
        ldr     r8, [sp, #32]           @ r8 = off_ms (yigittaki 5. arguman)
        mov     r4, r0                  @ r4 = led
        mov     r5, r1                  @ r5 = buzzer
        mov     r6, r2                  @ r6 = sayac
        mov     r7, r3                  @ r7 = acik sure

        mov     r0, r4
        bl      gpio_set                @ LED yan
sig_loop:
        cmp     r6, #0
        beq     sig_done                @ sayac 0 ise bitti
        mov     r0, r5
        bl      gpio_set                @ bip basla
        mov     r0, r7
        bl      delay_ms
        mov     r0, r5
        bl      gpio_clr                @ bip bitti
        mov     r0, r8
        bl      delay_ms
        sub     r6, r6, #1
        b       sig_loop
sig_done:
        mov     r0, #LED_HOLD_MS
        bl      delay_ms
        mov     r0, r4
        bl      gpio_clr                @ LED son
        pop     {r4-r8, r10, r11, pc}   @ yazmaclari geri yukle ve don

        .section .note.GNU-stack,"",%progbits
