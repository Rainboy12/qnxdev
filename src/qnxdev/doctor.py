"""Host readiness checks for QNX SDP 8.0 development.

Two readiness levels:
  * host-tooling: can qnxdev itself run (Python, QEMU present, ...).
  * qnx-guest:   can a QNX 8.0 guest be built and booted (needs the SDP,
    installed via the QNX Software Center under a free QNX Everywhere
    license; see docs/SDP-ACQUISITION.md).

Supported development hosts for SDP 8.0.5 (public release notes):
Ubuntu Desktop 24.04 / 22.04 LTS or RHEL 9, 64-bit x86_64.
QEMU 10 is recommended for the QNX Quick Start Target Image (QSTI);
older QEMU still boots the hand-built mkqnximage image.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess


def _run(cmd: list[str]) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return (out.stdout + out.stderr).strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _qemu_version(binary: str) -> str | None:
    out = _run([binary, "--version"])
    m = re.search(r"(\d+\.\d+\.\d+)", out)
    return m.group(1) if m else None


def _os_release() -> dict:
    info: dict[str, str] = {}
    try:
        with open("/etc/os-release", encoding="utf-8") as fh:
            for line in fh:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    info[k] = v.strip('"')
    except OSError:
        pass
    return info


def _mem_total_gb() -> float:
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / 1024 / 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0.0


def _disk_free_gb(path: str) -> float:
    try:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize / 1024**3
    except OSError:
        return 0.0


def doctor() -> dict:
    """Run all checks. Returns a JSON-serialisable report dict."""
    osr = _os_release()
    distro = f"{osr.get('NAME', platform.system())} {osr.get('VERSION_ID', '')}".strip()
    supported_hosts = {("Ubuntu", "22.04"), ("Ubuntu", "24.04")}
    host_supported = (osr.get("NAME"), osr.get("VERSION_ID")) in supported_hosts \
        or osr.get("ID") in ("rhel", "redhat")

    home = os.path.expanduser("~")
    qnx_home = os.path.join(home, "qnx800")
    env_sh = os.path.join(qnx_home, "qnxsdp-env.sh")
    startup_qemu = os.path.join(
        qnx_home, "target", "qnx", "aarch64le", "boot", "sys",
        "startup-qemu-virt")
    qsti_dir = os.path.join(qnx_home, "images", "qemu")

    qemu_aarch64 = shutil.which("qemu-system-aarch64")
    qemu_x86 = shutil.which("qemu-system-x86_64")
    qemu_ver = _qemu_version(qemu_aarch64) if qemu_aarch64 else None
    if not qemu_ver and qemu_x86:
        qemu_ver = _qemu_version(qemu_x86)

    checks = []

    def add(name: str, ok: bool, detail: str, level: str = "required"):
        checks.append({"name": name, "ok": bool(ok),
                       "detail": detail, "level": level})

    add("host_os", host_supported,
        f"{distro} (SDP 8.0 supports Ubuntu 22.04/24.04, RHEL 9, x86_64)")
    add("cpu_count", (os.cpu_count() or 0) >= 2,
        f"{os.cpu_count()} CPUs (QEMU guest defaults to 2)", "recommended")
    mem = _mem_total_gb()
    add("memory", mem >= 4,
        f"{mem:.1f} GiB RAM (QSTI default guest needs 4 GiB)", "recommended")
    add("disk_free_home", _disk_free_gb(home) >= 10,
        f"{_disk_free_gb(home):.1f} GiB free in $HOME (SDP needs ~10 GiB)",
        "recommended")
    add("qemu_aarch64", qemu_aarch64 is not None,
        qemu_aarch64 or "qemu-system-aarch64 not found "
        "(apt install qemu-system-arm)")
    add("qemu_x86_64", qemu_x86 is not None,
        qemu_x86 or "qemu-system-x86_64 not found "
        "(apt install qemu-system-x86)")
    if qemu_ver:
        major = int(qemu_ver.split(".")[0])
        add("qemu_version", major >= 8,
            f"QEMU {qemu_ver} (QNX recommends QEMU 10 for the QSTI; "
            f"{'OK' if major >= 10 else 'older than recommended, '
            'hand-built images still boot'})",
            "recommended")
    add("kvm", os.path.exists("/dev/kvm"),
        "/dev/kvm present (x86_64 guest can use KVM; aarch64 guest "
        "uses TCG on an x86_64 host)" if os.path.exists("/dev/kvm")
        else "/dev/kvm absent (x86_64 guest will use TCG, slower)",
        "recommended")

    sdp_present = os.path.isfile(env_sh)
    add("sdp_installed", sdp_present,
        env_sh if sdp_present else
        "no ~/qnx800/qnxsdp-env.sh - SDP 8.0 not installed "
        "(free QNX Everywhere license; see docs/SDP-ACQUISITION.md)",
        "qnx-guest")
    qcc = shutil.which("qcc")
    add("qcc_toolchain", qcc is not None,
        qcc or "qcc not on PATH (source ~/qnx800/qnxsdp-env.sh after "
        "installing the SDP)", "qnx-guest")
    add("mkqnximage", shutil.which("mkqnximage") is not None,
        "mkqnximage on PATH" if shutil.which("mkqnximage") else
        "mkqnximage not on PATH (ships with the SDP)", "qnx-guest")
    add("startup_qemu_virt", os.path.isfile(startup_qemu),
        startup_qemu if os.path.isfile(startup_qemu) else
        "startup-qemu-virt missing - install package "
        "com.qnx.qnx800.target.qemuvirt from the QNX Software Center",
        "qnx-guest")
    add("qsti_qemu", os.path.isdir(qsti_dir),
        qsti_dir if os.path.isdir(qsti_dir) else
        "QSTI for QEMU missing - install package "
        "com.qnx.qnx800.quickstart.qemu from the QNX Software Center",
        "qnx-guest")

    host_ok = all(c["ok"] for c in checks
                  if c["level"] in ("required", "recommended")
                  and c["name"].startswith(("host_", "cpu_", "memory",
                                            "disk_", "qemu_")))
    guest_ok = all(c["ok"] for c in checks if c["level"] == "qnx-guest")

    return {
        "tool": "qnxdev doctor",
        "qnx_version": "8.0",
        "host": distro,
        "checks": checks,
        "host_tooling_ready": host_ok,
        "qnx_guest_ready": guest_ok,
        "verdict": ("READY: host tooling + QNX guest"
                    if host_ok and guest_ok else
                    "READY: host tooling only - QNX guest blocked "
                    "(SDP 8.0 not installed; see docs/SDP-ACQUISITION.md)"
                    if host_ok else
                    "NOT READY: fix the failed host checks above"),
    }


def render_text(report: dict) -> str:
    lines = ["qnxdev doctor - QNX SDP 8.0 host readiness",
             f"host: {report['host']}", ""]
    for c in report["checks"]:
        mark = "OK  " if c["ok"] else ("--  " if c["level"] == "qnx-guest"
                                       else "FAIL")
        lines.append(f"[{mark}] {c['name']:<20} {c['detail']}")
    lines += ["", f"host tooling: {'READY' if report['host_tooling_ready'] else 'NOT READY'}",
              f"QNX guest:    {'READY' if report['qnx_guest_ready'] else 'BLOCKED (no SDP)'}",
              f"verdict: {report['verdict']}"]
    return "\n".join(lines)


def render_json(report: dict) -> str:
    return json.dumps(report, indent=2)
