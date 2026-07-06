# SPDX-License-Identifier: GPL-2.0-or-later
import threading

import attr

from ..factory import target_factory
from ..protocol import DigitalOutputProtocol
from ..util.agentwrapper import AgentWrapper
from .common import Driver

# Shared agent per (host, url) so multiple pin drivers share one FT232H handle.
_shared_agents = {}
_shared_lock = threading.Lock()


def _acquire_agent(host, url):
    key = (host, url)
    with _shared_lock:
        entry = _shared_agents.get(key)
        if entry is None:
            wrapper = AgentWrapper(host)
            proxy = wrapper.load("ft232hgpio")
            entry = {"wrapper": wrapper, "proxy": proxy, "refs": 0}
            _shared_agents[key] = entry
        entry["refs"] += 1
        return entry["proxy"]


def _release_agent(host, url):
    key = (host, url)
    with _shared_lock:
        entry = _shared_agents.get(key)
        if entry is None:
            return
        entry["refs"] -= 1
        if entry["refs"] <= 0:
            del _shared_agents[key]
            entry["wrapper"].close()


@target_factory.reg_driver
@attr.s(eq=False)
class FT232HGPIODriver(Driver, DigitalOutputProtocol):
    bindings = {
        "gpio": {"FT232HGPIO"},
    }

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        self._proxy = None

    def on_activate(self):
        self._proxy = _acquire_agent(self.gpio.host, self.gpio.url)

    def on_deactivate(self):
        self._proxy = None
        _release_agent(self.gpio.host, self.gpio.url)

    @Driver.check_active
    def get(self):
        return bool(self._proxy.get(self.gpio.url, self.gpio.bit, self.gpio.frequency))

    @Driver.check_active
    def set(self, status):
        self._proxy.set(self.gpio.url, self.gpio.bit, bool(status), self.gpio.frequency)
