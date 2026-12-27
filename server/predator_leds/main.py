from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from predator_leds import base_logo, cover_logo, infinity_mirror, keyboard

app = FastAPI(title="Predator LEDs")


@app.exception_handler(OSError)
def device_error(request: Request, error: OSError) -> JSONResponse:
  return JSONResponse({"detail": f"Could not reach the LED: {error}"}, status_code=503)


@app.put("/leds/base-logo")
def set_base_logo(state: base_logo.BaseLogo) -> base_logo.BaseLogo:
  base_logo.apply(state)
  return state


@app.put("/leds/infinity-mirror")
def set_infinity_mirror(state: infinity_mirror.InfinityMirror) -> infinity_mirror.InfinityMirror:
  infinity_mirror.apply(state)
  return state


@app.put("/leds/cover-logo")
def set_cover_logo(state: cover_logo.CoverLogo) -> cover_logo.CoverLogo:
  cover_logo.apply(state)
  return state


@app.put("/leds/keyboard")
def set_keyboard(state: keyboard.Keyboard) -> keyboard.Keyboard:
  keyboard.apply(state)
  return state
