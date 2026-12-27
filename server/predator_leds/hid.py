import fcntl
import os
import threading
import time

from predator_leds.common import Speed

# HIDIOCSFEATURE(9) from linux/hidraw.h
SET_FEATURE_REPORT = 0xC0094806

lock = threading.Lock()


def device_speed(speed: Speed) -> int:
  return 11 - 2 * speed  # 1-5 becomes 9, 7, 5, 3, 1, where 1 is the fastest


def checksum(packet: bytes) -> int:
  return (0xFF - sum(packet)) & 0xFF


# PredatorSense leaves a gap between packets too, without it the device might miss one
def send_packets(path: str, packets: list[bytes], delay: float) -> None:
  with lock:
    fd = os.open(path, os.O_WRONLY)
    try:
      for packet in packets:
        if len(packet) == 64:
          os.write(fd, bytes([0x00, *packet]))
        else:
          report = bytes([0x00, *packet, checksum(packet)])
          fcntl.ioctl(fd, SET_FEATURE_REPORT, report)
        time.sleep(delay)
    finally:
      os.close(fd)
