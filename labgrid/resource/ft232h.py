# SPDX-License-Identifier: GPL-2.0-or-later
"""Resource for a single FT232H GPIO line."""
import attr

from ..factory import target_factory
from .common import Resource


def pin_to_bit(name: str) -> int:
    """Translate an FT232H breakout pin label (C0..C7 / D0..D7) to a 0..15 bit."""
    name = name.strip().upper()
    if len(name) != 2 or name[0] not in ("C", "D") or not name[1].isdigit():
        raise ValueError(f"invalid FT232H pin {name!r} (expected C0..C7 or D0..D7)")
    offset = int(name[1])
    if offset > 7:
        raise ValueError(f"invalid FT232H pin index in {name!r} (0..7)")
    return offset + (8 if name[0] == "C" else 0)


@target_factory.reg_resource
@attr.s(eq=False)
class FT232HGPIO(Resource):
    """A single GPIO line on an FT232H breakout.

    Args:
        pin (str): breakout label, "C0".."C7" or "D0".."D7".
        url (str): pyftdi device URL, e.g. ``ftdi://ftdi:232h/1``.
        frequency (float): MPSSE sampling clock in Hz.
        host (str): optional remote host the FT232H is attached to (SSH agent);
            leave unset when the device is local to the exporter/client."""

    pin = attr.ib(validator=attr.validators.instance_of(str))
    url = attr.ib(default="ftdi://ftdi:232h/1", validator=attr.validators.instance_of(str))
    frequency = attr.ib(default=1_000_000.0, converter=float)
    host = attr.ib(default=None)

    @property
    def bit(self) -> int:
        return pin_to_bit(self.pin)
