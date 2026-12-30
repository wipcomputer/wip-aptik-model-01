"""Sonos driver: local UPnP RenderingControl on port 1400, via SoCo.

No pairing, account or Sonos app needed, and it works while the speaker is
playing an AirPlay stream. See docs/FINDINGS.md#sonos.
"""

# What this plugin is, for the page's Plugins tab (wallvol/plugins.py reads it without importing)
PLUGIN = {
    "name": "Sonos",
    "controls": "The volume of one Sonos or group.",
    "models": ["Any Sonos speaker"],
    "connects": "Found on your Wi-Fi. Nothing to sign in to.",
    "status": "Included",
    "official": False,          # an official, published API (or an open standard), or a workaround
    "api": "Workaround: Sonos's local control, not its published cloud API.",
}


import asyncio
from typing import Optional

import soco

from .base import Driver


class SonosDriver(Driver):
    kind = "sonos"
    brand = "Sonos"
    audio = True

    async def connect(self) -> None:
        self._zone = soco.SoCo(self.host)

    async def get_volume(self) -> Optional[float]:
        # SoCo is synchronous HTTP; keep it off the event loop
        return float(await asyncio.to_thread(lambda: self._zone.volume))

    async def set_volume(self, level: float) -> None:
        await asyncio.to_thread(setattr, self._zone, "volume", round(level))
