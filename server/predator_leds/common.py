import os
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$", examples=["#ff0000"])]
Brightness = Annotated[int, Field(ge=0, le=100, examples=[100])]
Speed = Annotated[int, Field(ge=1, le=5, examples=[3], description="5 is the fastest")]


class Effect(BaseModel):
  model_config = ConfigDict(extra="forbid")


def rgb(color: Color) -> bytes:
  return bytes.fromhex(color[1:])


def write_device(path: str, payload: bytes) -> None:
  fd = os.open(path, os.O_WRONLY)
  try:
    os.write(fd, payload)
  finally:
    os.close(fd)
