# Copyright 2026 Elyan Labs
# SPDX-License-Identifier: GPL-3.0-or-later
#
# hx: build for the machine you are on, or cross-build.
#   make                      native build for the machine you are on (ppc64le or aarch64)
#   make ARCH=ppc64le CROSS=powerpc64le-linux-gnu- STATIC=1    cross build for qemu-user smoke tests
#   make ARCH=aarch64 CROSS=aarch64-linux-gnu- STATIC=1
# Put /usr/bin first in PATH.
ARCH   ?= $(shell uname -m | sed s/arm64/aarch64/)
CROSS  ?=
CC      = $(CROSS)gcc
CFLAGS ?= -O2 -g -Wall -Wextra -std=gnu11 -fno-stack-protector
LDFLAGS += $(if $(STATIC),-static,)
BUILD  ?= build

COMMON = common/main.c common/isolate.c common/trace.c common/rng.c
ARCHSRC_ppc64le = arch/ppc64le/arch.c arch/ppc64le/insn_table.c arch/ppc64le/gen.c \
                  arch/ppc64le/selftest.c arch/ppc64le/tramp.S
ARCHSRC_aarch64 = arch/aarch64/arch.c arch/aarch64/insn_table.c arch/aarch64/gen.c \
                  arch/aarch64/selftest.c arch/aarch64/tramp.S
SRC = $(COMMON) $(ARCHSRC_$(ARCH))
ifeq ($(ARCHSRC_$(ARCH)),)
$(error no back end for ARCH=$(ARCH); use ARCH=ppc64le or ARCH=aarch64)
endif

$(BUILD)/hx: $(SRC) common/hx.h arch/$(ARCH)/insn.h
	mkdir -p $(BUILD)
	$(CC) $(CFLAGS) -o $@ $(SRC) $(LDFLAGS)

clean:
	rm -rf $(BUILD)
.PHONY: clean
