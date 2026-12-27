MODULE := predator-leds
PACKAGE_VERSION ?= dev

obj-m += $(MODULE).o
ccflags-y += -DPREDATOR_LEDS_VERSION=\"$(PACKAGE_VERSION)\"

KDIR ?= /lib/modules/$(shell uname -r)/build

.PHONY: all clean

all:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules

clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean
