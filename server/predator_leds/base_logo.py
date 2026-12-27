from typing import Annotated, Literal

from pydantic import Field

from predator_leds.common import Brightness, Color, Effect, Speed, rgb, write_device

DEVICE = "/dev/predator-base-logo"


class Static(Effect):
  effect: Literal["static"]
  color: Color
  brightness: Brightness

  def payload(self) -> bytes:
    return bytes([0x01, *rgb(self.color), self.brightness, 1])


class Breathing(Effect):
  effect: Literal["breathing"]
  color: Color
  brightness: Brightness
  speed: Speed

  def payload(self) -> bytes:
    return bytes([0x03, *rgb(self.color), self.brightness, self.speed])


class Neon(Effect):
  effect: Literal["neon"]
  brightness: Brightness
  speed: Speed

  def payload(self) -> bytes:
    return bytes([0x04, 0, 0, 0, self.brightness, self.speed])


BaseLogo = Annotated[Static | Breathing | Neon, Field(discriminator="effect")]


def apply(state: BaseLogo) -> None:
  write_device(DEVICE, state.payload())
