# QNX SDP 8.0 - build qnxwatch for a QNX target with qcc,
# or for the Linux host with gcc (simulation / smoke test).
#
#   make host            build ./qnxwatch with the host gcc
#   make run-host        build + run one sample on this host
#   make qnx-aarch64le   cross-compile for QNX 8.0 aarch64le (needs SDP)
#   make qnx-x86_64      cross-compile for QNX 8.0 x86_64 (needs SDP)
#   make image           stage qnxwatch-aarch64le as ./qnxwatch and build
#                        the bootable IFS image with mkifs (needs SDP).
#                        NOTE: mkifs embeds the file named `qnxwatch`, so
#                        the host (Linux) binary must NOT be in place
#                        when the image is built - this target swaps it
#                        out and restores the host binary afterwards.
#   make clean
#
# QNX targets use the SDP 8.0 GCC 12.2 toolchains (qcc -V specs
# gcc_ntoaarch64le / gcc_ntox86_64). Source qnxsdp-env.sh first:
#   source ~/qnx800/qnxsdp-env.sh

CC_HOST := gcc
QCC := qcc

CFLAGS := -O2 -Wall -Wextra

.PHONY: all host run-host qnx-aarch64le qnx-x86_64 image clean

all: host

host: qnxwatch

qnxwatch: qnxwatch.c
	$(CC_HOST) $(CFLAGS) -o $@ qnxwatch.c

run-host: host
	./qnxwatch --once
	./qnxwatch --once --json

qnx-aarch64le: qnxwatch-aarch64le

qnxwatch-aarch64le: qnxwatch.c
	@command -v $(QCC) >/dev/null 2>&1 || { \
		echo "qcc is not on PATH. Install QNX SDP 8.0 and run:"; \
		echo "  source ~/qnx800/qnxsdp-env.sh"; \
		exit 1; }
	$(QCC) -V gcc_ntoaarch64le $(CFLAGS) -o $@ qnxwatch.c

qnx-x86_64: qnxwatch-x86_64

qnxwatch-x86_64: qnxwatch.c
	@command -v $(QCC) >/dev/null 2>&1 || { \
		echo "qcc is not on PATH. Install QNX SDP 8.0 and run:"; \
		echo "  source ~/qnx800/qnxsdp-env.sh"; \
		exit 1; }
	$(QCC) -V gcc_ntox86_64 $(CFLAGS) -o $@ qnxwatch.c

image: qnxwatch-aarch64le
	@command -v mkifs >/dev/null 2>&1 || { \
		echo "mkifs is not on PATH. Install QNX SDP 8.0 and run:"; \
		echo "  source ~/qnx800/qnxsdp-env.sh"; \
		exit 1; }
	cp qnxwatch-aarch64le qnxwatch; \
	mkifs qnxwatch.bld ifs.bin; rc=$$?; \
	rm -f qnxwatch; $(MAKE) host >/dev/null; \
	exit $$rc

clean:
	rm -f qnxwatch qnxwatch-aarch64le qnxwatch-x86_64
