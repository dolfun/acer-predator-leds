import os
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

DEVICE = "/dev/predator-base-logo"

Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$", examples=["#ff0000"])]
Brightness = Annotated[int, Field(ge=0, le=100, examples=[100])]
Speed = Annotated[int, Field(ge=1, le=5, examples=[3], description="5 is the fastest")]


class Effect(BaseModel):
  model_config = ConfigDict(extra="forbid")


class Static(Effect):
  effect: Literal["static"]
  color: Color
  brightness: Brightness

  def payload(self) -> bytes:
    return bytes([0x01, *bytes.fromhex(self.color[1:]), self.brightness, 1])


class Breathing(Effect):
  effect: Literal["breathing"]
  color: Color
  brightness: Brightness
  speed: Speed

  def payload(self) -> bytes:
    return bytes([0x03, *bytes.fromhex(self.color[1:]), self.brightness, self.speed])


class Neon(Effect):
  effect: Literal["neon"]
  brightness: Brightness
  speed: Speed

  def payload(self) -> bytes:
    return bytes([0x04, 0, 0, 0, self.brightness, self.speed])


BaseLogo = Annotated[Static | Breathing | Neon, Field(discriminator="effect")]


def apply(state: BaseLogo) -> None:
  fd = os.open(DEVICE, os.O_WRONLY)
  try:
    os.write(fd, state.payload())
  finally:
    os.close(fd)
