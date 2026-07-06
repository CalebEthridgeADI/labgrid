# SPDX-License-Identifier: GPL-2.0-or-later

import threading

from pyftdi.gpio import GpioMpsseController

class _Device:
    def __init__(self, url, frequency):
        self._ctrl = GpioMpsseController()
        self._ctrl.configure(url, direction=0x0000, frequency=frequency)
        self._direction = 0x0000
        self._output = 0x0000
        self._lock = threading.Lock()

    def get(self, bit):
        with self._lock:
            value = int(self._ctrl.read(1)[0]) & 0xFFFF
        return bool(value & (1 << bit))

    def set(self, bit, status):
        mask = 1 << bit
        with self._lock:
            if not (self._direction & mask):
                self._direction |= mask
                self._ctrl.set_direction(mask, mask)
            if status:
                self._output |= mask
            else:
                self._output &= ~mask
            self._ctrl.write(self._output & self._direction)


_devices = {}

def _device(url, frequency):
    dev = _devices.get(url)
    if dev is None:
        dev = _Device(url, frequency)
        _devices[url] = dev
    return dev


def handle_get(url, bit, frequency=1_000_000):
    return _device(url, frequency).get(int(bit))


def handle_set(url, bit, status, frequency=1_000_000):
    _device(url, frequency).set(int(bit), bool(status))
    return True


methods = {
    "get": handle_get,
    "set": handle_set,
}
