from typing import Annotated, Literal

from pydantic import Field

from predator_leds.common import Brightness, Color, Effect, Speed, rgb, write_device

DEVICE = "/dev/predator-infinity-mirror"
ZONE_COUNT = 7
NO_COLORS = bytes(ZONE_COUNT * 3)

DIRECTIONS = {"right": 0x01, "left": 0x02}
DYNAMIC_EFFECTS = {
  "breathing": 0x01,
  "neon": 0x02,
  "snake": 0x09,
  "lightning": 0x0A,
  "stack": 0x0B,
  "motion-point": 0x0C,
  "zoom": 0x0D,
}


class Static(Effect):
  effect: Literal["static"]
  colors: Annotated[
    list[Color],
    Field(
      min_length=ZONE_COUNT, max_length=ZONE_COUNT, description="Left to right, seen from behind"
    ),
  ]
  brightness: Brightness

  def payload(self) -> bytes:
    return bytes([0x00, self.brightness, 0, 0]) + b"".join(rgb(color) for color in self.colors)


class Wave(Effect):
  effect: Literal["wave"]
  brightness: Brightness
  speed: Speed
  direction: Literal["right", "left"]

  def payload(self) -> bytes:
    return bytes([0x03, self.brightness, self.speed, DIRECTIONS[self.direction]]) + NO_COLORS


class Dynamic(Effect):
  effect: Literal["breathing", "neon", "snake", "lightning", "stack", "motion-point", "zoom"]
  brightness: Brightness
  speed: Speed

  def payload(self) -> bytes:
    return bytes([DYNAMIC_EFFECTS[self.effect], self.brightness, self.speed, 1]) + NO_COLORS


InfinityMirror = Annotated[Static | Wave | Dynamic, Field(discriminator="effect")]


def apply(state: InfinityMirror) -> None:
  write_device(DEVICE, state.payload())
