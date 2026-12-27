import fcntl
import os
import threading
import time

# HIDIOCSFEATURE(9) from linux/hidraw.h
SET_FEATURE_REPORT = 0xC0094806

# PredatorSense leaves this gap too, without it the device might miss a packet
PACKET_DELAY = 0.06

lock = threading.Lock()


def checksum(packet: bytes) -> int:
  return (0xFF - sum(packet)) & 0xFF


def send_packets(path: str, packets: list[bytes]) -> None:
  with lock:
    fd = os.open(path, os.O_WRONLY)
    try:
      for packet in packets:
        report = bytes([0x00, *packet, checksum(packet)])
        fcntl.ioctl(fd, SET_FEATURE_REPORT, report)
        time.sleep(PACKET_DELAY)
    finally:
      os.close(fd)
