import csv
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, Field

from predator_leds.common import Brightness, Color, Effect, Speed, rgb
from predator_leds.hid import device_speed, send_packets

DEVICE = "/dev/predator-keyboard"
PACKET_DELAY = 0.02

# WASD (MagKey) is a separate zone in the device, with 3 LEDs per key
WASD = ["W", "A", "S", "D"]

with open(Path(__file__).parent / "keys.csv") as file:
  KEY_OFFSETS = {
    row["key"]: int(row["payload_index"]) * 64 + int(row["byte_index"])
    for row in csv.DictReader(file)
    if row["key"] not in WASD
  }

DIRECTIONS = {
  "right": 0x01,
  "left": 0x02,
  "up": 0x03,
  "down": 0x04,
  "clockwise": 0x05,
  "counter-clockwise": 0x06,
}

COLOR_EFFECTS = {
  "breathing": 0x02,
  "snake": 0x05,
  "ripple": 0x06,
  "rain-drop": 0x0A,
  "lightning": 0x12,
  "fireball": 0x27,
  "snow": 0x28,
  "heartbeat": 0x29,
  "matrix": 0x2B,
}

START = [
  bytes([0x88, 0, 0, 0, 0, 0, 0]),
  bytes([0xB1, 0, 0, 0, 0, 0, 0]),
  bytes([0x08, 0x02, 0, 0, 0, 0, 0]),
]

# Makes WASD follow the rest of the keyboard
RELEASE_WASD = [
  *START,
  bytes([0x08, 0x02, 0x40, 0x0A, 0x32, 0x00, 0x00]),
  bytes([0x14, 0x00, 0x01, 0, 0, 0, 0]),
]


def device_brightness(brightness: Brightness) -> int:
  return brightness // 2


def whole_keyboard(
  effect: int, speed: int, brightness: Brightness, color: bytes, mode: int = 0, direction: int = 0
) -> list[bytes]:
  return [
    *RELEASE_WASD,
    *START,
    bytes([0x08, 0x02, effect, speed, device_brightness(brightness), mode, direction]),
    bytes([0x14, 0x00, 0x00, *color, 0x00]),
  ]


def check_keys(keys: dict[str, Color]) -> dict[str, Color]:
  unknown = [key for key in keys if key not in KEY_OFFSETS and key not in WASD]
  if unknown:
    raise ValueError(f"Unknown keys: {', '.join(unknown)}")
  return keys


class Static(Effect):
  effect: Literal["static"]
  color: Color
  brightness: Brightness

  def packets(self) -> list[bytes]:
    return whole_keyboard(0x01, 0x0A, self.brightness, rgb(self.color))


class PerKey(Effect):
  effect: Literal["per-key"]
  keys: Annotated[
    dict[str, Color],
    AfterValidator(check_keys),
    Field(
      description="Names are in keys.csv, keys left out are off",
      examples=[{"Esc": "#ff0000", "W": "#00ff00"}],
    ),
  ]
  brightness: Brightness

  def packets(self) -> list[bytes]:
    brightness = device_brightness(self.brightness)
    keyboard = bytearray(8 * 64)
    wasd = bytearray(64)
    for key, color in self.keys.items():
      led = bytes([0x00, *rgb(color)])
      if key in WASD:
        offset = WASD.index(key) * 12
        wasd[offset : offset + 12] = led * 3
      else:
        offset = KEY_OFFSETS[key]
        keyboard[offset : offset + 4] = led

    prepare_wasd = [
      bytes([0x08, 0x02, 0x4F, 0x0A, brightness, 0x00, 0x00]),
      bytes([0x14, 0x00, 0x01, 0, 0, 0, 0]),
    ]
    return [
      *START,
      bytes([0x12, 0x00, 0x00, 0x08, 0, 0, 0]),
      *(bytes(keyboard[i : i + 64]) for i in range(0, len(keyboard), 64)),
      bytes([0x08, 0x02, 0x33, 0x05, brightness, 0x08, 0x01]),
      *START,
      *prepare_wasd,
      bytes([0x13, 0x00, 0x00, 0x08, 0, 0, 0]),
      bytes(wasd),
      bytes([0x08, 0x02, 0x4F, 0x05, brightness, 0x08, 0x01]),
    ]


class Wave(Effect):
  effect: Literal["wave"]
  brightness: Brightness
  speed: Speed
  direction: Literal["right", "left", "up", "down", "clockwise", "counter-clockwise"]

  def packets(self) -> list[bytes]:
    direction = DIRECTIONS[self.direction]
    return whole_keyboard(
      0x03, device_speed(self.speed), self.brightness, bytes(3), direction=direction
    )


class Neon(Effect):
  effect: Literal["neon"]
  brightness: Brightness
  speed: Speed

  def packets(self) -> list[bytes]:
    return whole_keyboard(0x08, device_speed(self.speed), self.brightness, bytes(3))


class Dazzling(Effect):
  effect: Literal["dazzling"]
  brightness: Brightness
  speed: Speed

  def packets(self) -> list[bytes]:
    return whole_keyboard(0x2A, device_speed(self.speed), self.brightness, b"\xff\xff\xff")


class ColorEffect(Effect):
  effect: Literal[
    "breathing",
    "snake",
    "ripple",
    "rain-drop",
    "lightning",
    "fireball",
    "snow",
    "heartbeat",
    "matrix",
  ]
  color: Color | Literal["auto"]
  brightness: Brightness
  speed: Speed

  def packets(self) -> list[bytes]:
    effect = COLOR_EFFECTS[self.effect]
    speed = device_speed(self.speed)
    if self.color == "auto":
      return whole_keyboard(effect, speed, self.brightness, bytes(3), mode=0xE0)
    return whole_keyboard(effect, speed, self.brightness, rgb(self.color))


Keyboard = Annotated[
  Static | PerKey | Wave | Neon | Dazzling | ColorEffect, Field(discriminator="effect")
]


def apply(state: Keyboard) -> None:
  send_packets(DEVICE, state.packets(), PACKET_DELAY)
