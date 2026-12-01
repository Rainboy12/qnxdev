# {{PROJECT}} - QNX 8.0 project scaffolded by qnxdev {{VERSION}}
#
# Target: QNX SDP 8.0, aarch64le (QEMU virt machine).
# Toolchain: qcc (SDP 8.0, GCC 12.2, spec gcc_ntoaarch64le).
#
# Build the demo app for the Linux host (simulation / smoke test):
#   make run-host
#
# Cross-compile it for QNX (needs the SDP - see qnxdev docs):
#   source ~/qnx800/qnxsdp-env.sh
#   make qnx-aarch64le
#
# Validate the mkifs buildfile (no SDP needed):
#   qnxdev buildfile check {{PROJECT}}.bld
#
# Build a bootable image (needs the SDP):
#   source ~/qnx800/qnxsdp-env.sh
#   mkifs {{PROJECT}}.bld ifs.bin
#   # or the recommended path:
#   mkqnximage --type=qemu --arch=aarch64le --hostname={{PROJECT}} \
#       --clean --build --noprompt --ssh-ident=~/.ssh/id_ed25519.pub
#
# Boot it under QEMU (needs the SDP-built image):
#   ./run-qemu-aarch64le.sh
#   ssh -p 2222 root@localhost
#
# Files:
#   qnxwatch.c            system-health monitor (POSIX C, runs on QNX and Linux)
#   {{PROJECT}}.bld       mkifs buildfile for the aarch64le QEMU target
#   Makefile              host + qcc cross-compile targets
#   run-qemu-aarch64le.sh QEMU launcher (via `qnxdev qemu run`)
