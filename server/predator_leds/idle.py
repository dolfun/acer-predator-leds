import logging
import select
import time

from predator_leds import keyboard, state

ACTIVITY_DEVICE = "/dev/predator-keyboard-activity"
OFF = keyboard.Static(effect="static", color="#000000", brightness=0)

logger = logging.getLogger("uvicorn.error")
last_activity = time.monotonic()
is_off = False


def touch() -> None:
  global last_activity, is_off
  last_activity = time.monotonic()
  is_off = False


def turn_on() -> None:
  with state.lock:
    if is_off and state.current.keyboard:
      keyboard.apply(state.current.keyboard)
    touch()


def turn_off_if_idle() -> None:
  global is_off
  with state.lock:
    timeout = state.current.keyboard_timeout
    if is_off or not timeout or not state.current.keyboard:
      return

    if time.monotonic() - last_activity >= timeout:
      keyboard.apply(OFF)
      is_off = True


def time_asleep() -> float:
  # Only the first clock keeps counting while the laptop sleeps or hibernates
  return time.clock_gettime(time.CLOCK_BOOTTIME) - time.clock_gettime(time.CLOCK_MONOTONIC)


def restore_after_sleep() -> None:
  time.sleep(2)  # the USB LEDs need a moment to come back
  with state.lock:
    state.restore()
    touch()


def watch() -> None:
  asleep = time_asleep()
  while True:
    try:
      with open(ACTIVITY_DEVICE, "rb", buffering=0) as activity:
        while True:
          pressed, _, _ = select.select([activity], [], [], 1)
          if time_asleep() - asleep > 1:
            asleep = time_asleep()
            restore_after_sleep()

          if pressed:
            activity.read(1)
            turn_on()
          else:
            turn_off_if_idle()
    except OSError as error:
      logger.warning("Keyboard timeout is not working, trying again: %s", error)
      time.sleep(10)
