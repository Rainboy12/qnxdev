"""QEMU launch support for QNX 8.0 guests.

The aarch64le command line is the verified reference from the public
Apache-2.0 project evaaliya/qnx-macos-qemu (qemu-aarch64le/run.sh), which
boots a QNX SDP 8.0 aarch64le image built with:
    mkqnximage --type=qemu --arch=aarch64le --hostname=<name> \\
        --clean --build --noprompt --ssh-ident=<pubkey>
producing output/ifs.bin + output/disk-qemu.vmdk.

Reference: https://github.com/evaaliya/qnx-macos-qemu
QNX docs: QSTI for QEMU Getting Started
  (https://www.qnx.com/developers/docs/qnxeverywhere/com.qnx.doc.target_images/topic/qsti_qemu/getting_started.html)

The QNX Quick Start Target Image (QSTI) itself is launched with
`mkqnximage --run` from the SDP install (~/qnx800/images/qemu).
"""

from __future__ import annotations

import os
import shutil
import subprocess

QEMU_AARCH64 = "qemu-system-aarch64"
QEMU_X86_64 = "qemu-system-x86_64"
DEFAULT_MAC = "52:54:00:b4:ae:64"
DEFAULT_SSH_PORT = 2222
DEFAULT_HTTP_PORT = 8000


def build_aarch64_cmd(image: str, disk: str | None = None,
                      ssh_port: int = DEFAULT_SSH_PORT,
                      http_port: int = DEFAULT_HTTP_PORT,
                      memory: str = "1G", smp: int = 2,
                      out_dir: str = "output",
                      accel: str = "tcg") -> list[str]:
    """QEMU command line for a QNX 8.0 aarch64le image on a virt machine."""
    cmd = [QEMU_AARCH64,
           "-machine", "virt",
           "-cpu", "cortex-a57",
           "-smp", str(smp),
           "-accel", accel,
           "-m", memory]
    if disk:
        cmd += ["-drive", f"file={disk},if=none,id=drv0",
                "-device", "virtio-blk-device,drive=drv0"]
    cmd += ["-netdev", "user,id=net0,"
            f"hostfwd=tcp:127.0.0.1:{ssh_port}-:22,"
            f"hostfwd=tcp:127.0.0.1:{http_port}-:8000",
            "-device", f"virtio-net-device,netdev=net0,mac={DEFAULT_MAC}",
            "-pidfile", os.path.join(out_dir, "qemu.pid"),
            "-nographic",
            "-serial", f"file:{os.path.join(out_dir, 'serial.log')}",
            "-monitor", "none",
            "-kernel", image,
            "-object", "rng-random,filename=/dev/urandom,id=rng0",
            "-device", "virtio-rng-device,rng=rng0"]
    return cmd


def qemu_available() -> dict:
    """Check the QEMU binaries qnxdev needs."""
    result = {}
    for name, binary in (("aarch64", QEMU_AARCH64),
                         ("x86_64", QEMU_X86_64)):
        path = shutil.which(binary)
        version = None
        if path:
            try:
                out = subprocess.run([binary, "--version"],
                                     capture_output=True, text=True,
                                     timeout=10)
                import re
                m = re.search(r"(\d+\.\d+\.\d+)",
                              out.stdout + out.stderr)
                version = m.group(1) if m else None
            except (OSError, subprocess.TimeoutExpired):
                pass
        result[name] = {"binary": binary, "path": path, "version": version}
    return result


def check_image(image: str, disk: str | None) -> list[str]:
    problems = []
    if not image:
        problems.append("no --image given (a QNX IFS image, e.g. "
                        "output/ifs.bin from mkqnximage --build)")
    elif not os.path.isfile(image):
        problems.append(
            f"image not found: {image}\n"
            "  Build one with the SDP (after sourcing qnxsdp-env.sh):\n"
            "    mkqnximage --type=qemu --arch=aarch64le "
            "--hostname=qnxdev --clean --build --noprompt "
            "--ssh-ident=~/.ssh/id_ed25519.pub\n"
            "  Or boot the prebuilt QSTI with: mkqnximage --run "
            "(package com.qnx.qnx800.quickstart.qemu)")
    if disk and not os.path.isfile(disk):
        problems.append(f"disk image not found: {disk}")
    return problems


def run_qemu(cmd: list[str], timeout: int | None = None) -> int:
    """Execute a QEMU command in the foreground (user stops with Ctrl-C)."""
    print(" ".join(cmd))
    try:
        proc = subprocess.run(cmd, timeout=timeout)
        return proc.returncode
    except KeyboardInterrupt:
        return 130
