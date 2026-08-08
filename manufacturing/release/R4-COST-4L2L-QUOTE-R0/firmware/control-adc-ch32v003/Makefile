all: build

TARGET := control_adc
TARGET_MCU ?= CH32V003

# Point this at the ch32fun/ch32fun directory.  Keeping the framework outside
# this repository avoids vendoring a moving toolchain into the PCB sources.
CH32FUN ?= ../../../third_party/ch32fun/ch32fun
include $(CH32FUN)/ch32fun.mk

flash: cv_flash
clean: cv_clean
