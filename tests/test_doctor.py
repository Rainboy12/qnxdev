"""Tests for `qnxdev doctor`."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from qnxdev.doctor import doctor, render_json, render_text  # noqa: E402


def test_doctor_returns_report():
    report = doctor()
    assert report["qnx_version"] == "8.0"
    assert isinstance(report["checks"], list)
    assert report["checks"], "doctor must run at least one check"
    names = {c["name"] for c in report["checks"]}
    for expected in ("host_os", "qemu_aarch64", "qemu_x86_64",
                     "sdp_installed", "qcc_toolchain", "mkqnximage",
                     "startup_qemu_virt", "qsti_qemu"):
        assert expected in names, f"missing check {expected}"
    for c in report["checks"]:
        assert set(c) == {"name", "ok", "detail", "level"}
        assert isinstance(c["ok"], bool)
    assert isinstance(report["host_tooling_ready"], bool)
    assert isinstance(report["qnx_guest_ready"], bool)
    assert isinstance(report["verdict"], str)


def test_doctor_json_round_trips():
    report = doctor()
    parsed = json.loads(render_json(report))
    assert parsed["qnx_version"] == "8.0"


def test_doctor_text_mentions_verdict():
    report = doctor()
    text = render_text(report)
    assert "qnxdev doctor" in text
    assert "verdict:" in text
