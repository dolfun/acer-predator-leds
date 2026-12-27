import threading
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from predator_leds import idle, state
from predator_leds.base_logo import BaseLogo
from predator_leds.cover_logo import CoverLogo
from predator_leds.infinity_mirror import InfinityMirror
from predator_leds.keyboard import Keyboard

WEB_UI = Path(__file__).parents[2] / "index.html"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
  state.restore()
  threading.Thread(target=idle.watch, daemon=True).start()
  yield


app = FastAPI(title="Predator LEDs", lifespan=lifespan)
app.add_middleware(
  CORSMiddleware,
  allow_origins=["https://dolfun.github.io"],
  allow_methods=["GET", "PUT"],
  allow_headers=["Content-Type"],
)


@app.exception_handler(OSError)
def device_error(request: Request, error: OSError) -> JSONResponse:
  return JSONResponse({"detail": f"Could not reach the LED: {error}"}, status_code=503)


@app.get("/", include_in_schema=False)
def web_ui() -> FileResponse:
  return FileResponse(WEB_UI)


@app.get("/leds")
def get_leds() -> state.State:
  return state.current


@app.put("/leds/base-logo")
def set_base_logo(settings: BaseLogo) -> BaseLogo:
  state.update("base_logo", settings)
  return settings


@app.put("/leds/infinity-mirror")
def set_infinity_mirror(settings: InfinityMirror) -> InfinityMirror:
  state.update("infinity_mirror", settings)
  return settings


@app.put("/leds/cover-logo")
def set_cover_logo(settings: CoverLogo) -> CoverLogo:
  state.update("cover_logo", settings)
  return settings


@app.put("/leds/keyboard")
def set_keyboard(settings: Keyboard) -> Keyboard:
  with state.lock:
    state.update("keyboard", settings)
    idle.touch()
  return settings


class KeyboardTimeout(BaseModel):
  seconds: state.Seconds


@app.put("/leds/keyboard/timeout")
def set_keyboard_timeout(timeout: KeyboardTimeout) -> KeyboardTimeout:
  state.set_keyboard_timeout(timeout.seconds)
  idle.turn_on()
  return timeout
