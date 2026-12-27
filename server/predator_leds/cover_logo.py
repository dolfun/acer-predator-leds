from typing import Annotated, Literal

from pydantic import Field

from predator_leds.common import Brightness, Color, Effect, Speed, rgb
from predator_leds.hid import send_packets

DEVICE = "/dev/predator-cover-logo"
ZONE_COUNT = 3

WAVE_DIRECTIONS = {"up-left": 0x01, "up-right": 0x02, "right": 0x03, "down": 0x04}
SNAKE_DIRECTIONS = {"right": 0x01, "down": 0x02}

Rainbow = Literal["rainbow"]


def device_speed(speed: Speed) -> int:
  return 11 - 2 * speed  # 1-5 becomes 9, 7, 5, 3, 1, where 1 is the fastest


def color_or_rainbow(
  effect: int, color: Color | Rainbow, brightness: Brightness, speed: Speed, direction: int
) -> list[bytes]:
  if color == "rainbow":
    return [
      bytes([0x14, effect, 0x00, 0, 0, 0, 0x03]),
      bytes([0x08, 0x00, effect, device_speed(speed), brightness, 0x08, direction]),
    ]

  return [
    bytes([0x14, effect, 0x00, *rgb(color), 0x02]),
    bytes([0x08, 0x00, effect, device_speed(speed), brightness, 0x00, direction]),
  ]


class Static(Effect):
  effect: Literal["static"]
  colors: Annotated[list[Color], Field(min_length=ZONE_COUNT, max_length=ZONE_COUNT)] | Rainbow
  brightness: Brightness

  def packets(self) -> list[bytes]:
    if self.colors == "rainbow":
      return [
        bytes([0x14, 0x01, 0x00, 0, 0, 0, 0x03]),
        bytes([0x08, 0x00, 0x01, 0x09, self.brightness, 0x08, 0x01]),
      ]

    return [
      bytes([0x08, 0x01, 0x01, 0x05, self.brightness, 0x01, 0x00]),
      *(
        bytes([0x14, 0x01, zone, *rgb(color), 0x03])
        for zone, color in enumerate(self.colors, start=1)
      ),
    ]


class Breathing(Effect):
  effect: Literal["breathing"]
  color: Color | Rainbow
  brightness: Brightness
  speed: Speed

  def packets(self) -> list[bytes]:
    return color_or_rainbow(0x02, self.color, self.brightness, self.speed, 0x04)


class Wave(Effect):
  effect: Literal["wave"]
  brightness: Brightness
  speed: Speed
  direction: Literal["up-left", "up-right", "right", "down"]

  def packets(self) -> list[bytes]:
    direction = WAVE_DIRECTIONS[self.direction]
    return [
      bytes([0x14, 0x03, 0x00, 0, 0, 0, 0x02]),
      bytes([0x08, 0x00, 0x03, device_speed(self.speed), self.brightness, 0x08, direction]),
    ]


class Snake(Effect):
  effect: Literal["snake"]
  color: Color | Rainbow
  brightness: Brightness
  speed: Speed
  direction: Literal["right", "down"]

  def packets(self) -> list[bytes]:
    direction = SNAKE_DIRECTIONS[self.direction]
    return color_or_rainbow(0x05, self.color, self.brightness, self.speed, direction)


class Neon(Effect):
  effect: Literal["neon"]
  brightness: Brightness
  speed: Speed

  def packets(self) -> list[bytes]:
    return [
      bytes([0x14, 0x08, 0x00, 0, 0, 0, 0x02]),
      bytes([0x08, 0x00, 0x08, device_speed(self.speed), self.brightness, 0x08, 0x03]),
    ]


CoverLogo = Annotated[Static | Breathing | Wave | Snake | Neon, Field(discriminator="effect")]


def apply(state: CoverLogo) -> None:
  send_packets(DEVICE, state.packets())
