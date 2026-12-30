"""Demo devices: virtual speakers, a sauna, a grill and lights, so anyone can
try the panel without the hardware.

They start unplugged. Plugging one in (the panel page's "Demo devices", or
"Plug in the demo devices" in setup) puts it on the network, so setup's scan
finds it like a real device; unplugging it drops it off, and panels using it
show OFFLINE until it's back. The web demo (wallvol/web/virtual.js) has the
same list.

Each device keeps its level in memory, shared by every panel, so a change from
one knob shows up on any other panel controlling it. Nothing is sent anywhere.
"""

from typing import Any, Optional

from .base import Driver

import time

_LEVELS: dict = {}
_TEMPS: dict = {}     # simulated current temperature per device, for get_reading
_ENDS: dict = {}      # simulated sauna session end (epoch seconds)

# Hosts of the plugged-in demo devices. The server loads it from config.json
# and changes it when one is plugged in or out.
PLUGGED: set = set()


def is_plugged(host: str) -> bool:
    # Devices set up from the older demo list ("sim:...") are always plugged in
    return not host.startswith("demo:") or host in PLUGGED


def demo_id(host: str) -> str:
    # "demo-" keeps them apart from a real speaker with the same name
    return "demo-" + host.split(":", 1)[1]


def reset() -> None:
    """Start over: every demo device unplugged, off and cold."""
    PLUGGED.clear()
    for host in [h for h in _LEVELS if h.startswith("demo:")]:
        _LEVELS.pop(host, None)
        _TEMPS.pop(host, None)
        _ENDS.pop(host, None)


class _SimDriver(Driver):
    start: float = 0

    def __init__(self, host: str, **options: Any) -> None:
        super().__init__(host, **options)
        _LEVELS.setdefault(host, self.start)

    def _check(self) -> None:
        if not is_plugged(self.host):
            raise ConnectionError("no route to host (the demo device is unplugged)")

    async def connect(self) -> None:
        self._check()

    async def get_volume(self) -> Optional[float]:
        self._check()
        return _LEVELS[self.host]

    async def set_volume(self, level: float) -> None:
        self._check()
        _LEVELS[self.host] = level


class SimLightDriver(_SimDriver):
    kind = "sim-light"
    brand = "Simulated light"
    control = "switch"
    unit = ""


class SimSpeakerDriver(_SimDriver):
    kind = "sim-speaker"
    brand = "Simulated speaker"
    audio = True
    start = 30


class SimDimmerDriver(_SimDriver):
    kind = "sim-dimmer"
    brand = "Simulated dimmer"
    start = 60


class _SimHeater(_SimDriver):
    """Heats toward the target about 1 degree per second; cools when off."""
    ambient = 70.0

    async def get_reading(self):
        self._check()
        now = time.monotonic()
        temp, last = _TEMPS.get(self.host, (self.ambient, now))
        level = _LEVELS[self.host]
        goal = self.display_min + level / 100 * (self.display_max - self.display_min) if level > 0 else self.ambient
        step = min(abs(goal - temp), now - last)
        temp += step if goal > temp else -step
        _TEMPS[self.host] = (temp, now)
        return {"now": round(temp)}


class SimSaunaDriver(_SimHeater):
    kind = "sim-sauna"
    brand = "Simulated sauna"
    control = "temperature"
    unit = "°F"
    display_min, display_max = 110, 195   # HUUM-style target range
    startable = True
    session_s = 3 * 3600   # like HUUM's default session

    async def set_volume(self, level: float) -> None:
        was_on = _LEVELS[self.host] > 0
        await super().set_volume(level)
        if level > 0 and not was_on:
            _ENDS[self.host] = int(time.time()) + self.session_s
        elif level <= 0:
            _ENDS.pop(self.host, None)

    async def get_reading(self):
        reading = await super().get_reading()
        if _LEVELS[self.host] > 0 and self.host in _ENDS:
            reading["ends"] = _ENDS[self.host]
            reading["starts"] = _ENDS[self.host] - self.session_s
        return reading


class SimGrillDriver(_SimHeater):
    kind = "sim-grill"
    brand = "Simulated grill"
    control = "temperature"
    unit = "°F"
    display_min, display_max = 165, 500   # Traeger-style target range


# The demo devices: (name, driver, host, model). The model is what setup and
# the panel show as the brand. virtual.js DEMO is the same list.
DEVICES = [
    ("Den", "sim-speaker", "demo:den", "HomePod"),
    ("Kitchen", "sim-speaker", "demo:kitchen", "HomePod mini"),
    ("Studio", "sim-speaker", "demo:studio", "Syng Cell Alpha"),
    ("Bedroom", "sim-speaker", "demo:bedroom", "Sonos Five"),
    ("Sauna", "sim-sauna", "demo:sauna", "HUUM sauna"),
    ("Backyard", "sim-grill", "demo:grill", "Traeger grill"),
    ("Outside Light", "sim-light", "demo:outside-light", "Matter plug"),
    ("Kitchen Lights", "sim-dimmer", "demo:kitchen-lights", "Matter dimmer"),
]
