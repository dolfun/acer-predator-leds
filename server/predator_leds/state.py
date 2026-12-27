import logging
import os
import threading
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from predator_leds import base_logo, cover_logo, infinity_mirror, keyboard
from predator_leds.base_logo import BaseLogo
from predator_leds.cover_logo import CoverLogo
from predator_leds.infinity_mirror import InfinityMirror
from predator_leds.keyboard import Keyboard

STATE_HOME = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
STATE_FILE = STATE_HOME / "predator-leds/state.json"

LEDS = {
  "base_logo": base_logo,
  "infinity_mirror": infinity_mirror,
  "cover_logo": cover_logo,
  "keyboard": keyboard,
}

logger = logging.getLogger("uvicorn.error")
lock = threading.RLock()

Seconds = Annotated[int, Field(ge=0, examples=[30], description="0 to never turn off")]


class State(BaseModel):
  model_config = ConfigDict(alias_generator=lambda name: name.replace("_", "-"))

  base_logo: BaseLogo | None = None
  infinity_mirror: InfinityMirror | None = None
  cover_logo: CoverLogo | None = None
  keyboard: Keyboard | None = None
  keyboard_timeout: Seconds = 0


current = State()


def update(led: str, settings: BaseModel) -> None:
  with lock:
    LEDS[led].apply(settings)
    setattr(current, led, settings)
    save()


def set_keyboard_timeout(seconds: Seconds) -> None:
  with lock:
    current.keyboard_timeout = seconds
    save()


def save() -> None:
  STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
  temporary = STATE_FILE.with_suffix(".tmp")
  temporary.write_text(current.model_dump_json(by_alias=True, indent=2))
  temporary.replace(STATE_FILE)


def restore() -> None:
  if not STATE_FILE.exists():
    return

  try:
    saved = State.model_validate_json(STATE_FILE.read_text())
  except ValidationError as error:
    logger.warning("Ignoring the saved state, it is not valid: %s", error)
    return

  with lock:
    current.keyboard_timeout = saved.keyboard_timeout
    for led, module in LEDS.items():
      settings = getattr(saved, led)
      if settings is None:
        continue

      setattr(current, led, settings)
      try:
        module.apply(settings)
      except OSError as error:
        logger.warning("Could not restore %s: %s", led, error)
