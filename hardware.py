"""LED ve buzzer kontrolu.

Asil isi ARM assembly ile yazilmis asm/libgpioasm.so yapar.
Python sadece ctypes ile o fonksiyonlari cagirir.
"""
import ctypes
import threading

import config

_lib = None
_lock = threading.Lock()


def init():
    """Assembly kutuphanesini yukle ve pinleri cikis yap."""
    global _lib
    if config.SIMULATE:
        print("[DONANIM] Simulasyon modu: LED/buzzer yerine ekrana yazilacak")
        return False
    lib = ctypes.CDLL(config.ASM_LIB)
    lib.gpio_init.argtypes = []
    lib.signal.argtypes = [ctypes.c_int] * 5
    for name in ("gpio_out", "gpio_set", "gpio_clr", "delay_ms"):
        getattr(lib, name).argtypes = [ctypes.c_int]
    if lib.gpio_init() != 0:
        raise RuntimeError("/dev/gpiomem acilamadi (gpio grubunda misin? sudo usermod -aG gpio pi)")
    for pin in (config.PIN_GREEN, config.PIN_RED, config.PIN_BUZZER):
        lib.gpio_out(pin)
        lib.gpio_clr(pin)
    _lib = lib
    print("[DONANIM] ARM assembly GPIO kutuphanesi hazir")
    return True


def success():
    """Yesil LED + 1 uzun bip."""
    with _lock:
        if _lib:
            _lib.signal(config.PIN_GREEN, config.PIN_BUZZER, 1, 400, 0)
        else:
            print("[DONANIM] YESIL LED + biiip")


def failure():
    """Kirmizi LED + 3 kisa bip."""
    with _lock:
        if _lib:
            _lib.signal(config.PIN_RED, config.PIN_BUZZER, 3, 120, 100)
        else:
            print("[DONANIM] KIRMIZI LED + bip bip bip")


def ready_blink():
    """Sistem acildiginda iki LED'i kisaca yakar (hazirim isareti)."""
    with _lock:
        if _lib:
            _lib.gpio_set(config.PIN_GREEN)
            _lib.gpio_set(config.PIN_RED)
            _lib.delay_ms(300)
            _lib.gpio_clr(config.PIN_GREEN)
            _lib.gpio_clr(config.PIN_RED)
