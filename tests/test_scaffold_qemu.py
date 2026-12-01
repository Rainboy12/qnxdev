"""Tests for scaffolding, the qnxwatch demo, and QEMU command generation."""

import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from qnxdev.buildfile import check_buildfile  # noqa: E402
from qnxdev.qemu import build_aarch64_cmd, check_image  # noqa: E402
from qnxdev.scaffold import scaffold  # noqa: E402


def test_scaffold_creates_all_files(tmp_path):
    created = scaffold("qnxwatch", str(tmp_path / "qnxwatch"))
    names = {os.path.basename(p) for p in created}
    assert names == {"qnxwatch.c", "qnxwatch.bld", "Makefile",
                     "run-qemu-aarch64le.sh", "README.md"}
    assert os.access(str(tmp_path / "qnxwatch" / "run-qemu-aarch64le.sh"),
                     os.X_OK)


def test_scaffold_buildfile_is_valid(tmp_path):
    scaffold("qnxwatch", str(tmp_path / "qnxwatch"))
    report = check_buildfile(str(tmp_path / "qnxwatch" / "qnxwatch.bld"))
    assert report.ok, report.summary()


def test_scaffold_unknown_arch_rejected(tmp_path):
    with pytest.raises(ValueError):
        scaffold("qnxwatch", str(tmp_path / "x"), arch="x86_64")


def test_qnxwatch_compiles_and_runs_on_host(tmp_path):
    scaffold("demo", str(tmp_path / "demo"))
    src = str(tmp_path / "demo" / "qnxwatch.c")
    exe = str(tmp_path / "qnxwatch")
    r = subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-o", exe, src],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    r = subprocess.run([exe, "--once", "--json"], capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout.strip())
    assert data["sysname"] == "Linux"  # host simulation; "QNX" on target
    assert data["ncpu"] >= 1
    assert data["mem_total_kb"] > 0
    assert data["processes"] >= 1


def test_qnxwatch_text_output(tmp_path):
    scaffold("demo", str(tmp_path / "demo"))
    src = str(tmp_path / "demo" / "qnxwatch.c")
    exe = str(tmp_path / "qnxwatch")
    subprocess.run(["gcc", "-O2", "-o", exe, src], check=True)
    r = subprocess.run([exe, "--once"], capture_output=True, text=True)
    assert r.returncode == 0
    assert r.stdout.startswith("[qnxwatch] sys=")


def test_qnxwatch_unknown_arg_fails(tmp_path):
    scaffold("demo", str(tmp_path / "demo"))
    src = str(tmp_path / "demo" / "qnxwatch.c")
    exe = str(tmp_path / "qnxwatch")
    subprocess.run(["gcc", "-O2", "-o", exe, src], check=True)
    r = subprocess.run([exe, "--bogus"], capture_output=True, text=True)
    assert r.returncode == 2


def test_aarch64_qemu_cmdline(tmp_path):
    img = str(tmp_path / "ifs.bin")
    open(img, "wb").close()
    disk = str(tmp_path / "disk.vmdk")
    open(disk, "wb").close()
    cmd = build_aarch64_cmd(img, disk=disk, ssh_port=2222, http_port=8000)
    text = " ".join(cmd)
    assert cmd[0] == "qemu-system-aarch64"
    assert "-machine virt" in text
    assert "-cpu cortex-a57" in text
    assert "-accel tcg" in text
    assert "-kernel " + img in text
    assert "virtio-blk-device" in text
    assert "virtio-net-device" in text
    assert "hostfwd=tcp:127.0.0.1:2222-:22" in text
    assert "hostfwd=tcp:127.0.0.1:8000-:8000" in text
    assert "virtio-rng-device" in text
    assert "-serial file:" in text
    assert "-monitor none" in text
    # forwarded ports must bind to localhost only (never 0.0.0.0)
    assert "0.0.0.0" not in text


def test_check_image_missing(tmp_path):
    problems = check_image(str(tmp_path / "nope.bin"), None)
    assert problems
    assert any("mkqnximage" in p for p in problems)


def test_check_image_ok(tmp_path):
    img = tmp_path / "ifs.bin"
    img.write_bytes(b"fake")
    assert check_image(str(img), None) == []
