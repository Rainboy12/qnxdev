"""Tests for the mkifs buildfile checker."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from qnxdev.buildfile import check_buildfile  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def _write(tmp_path, text, name="test.bld"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


VALID = """\
# qnxwatch buildfile - QNX SDP 8.0, aarch64le
[virtual=aarch64le,raw] .bootstrap = {
    startup-qemu-virt
    PATH=/proc/boot LDQNX=/proc/boot/ldqnx-64.so.2 procnto-smp-instr -vv
}

[+script] .script = {
    procmgr_symlink ../../proc/boot/libc.so.2 /usr/lib/ldqnx.so.2
    display_msg "starting"
    reopen
    qnxwatch --once
}

[type=link] /tmp=/dev/shmem
[type=link] /usr/lib/ldqnx.so.2=/proc/boot/libc.so

libc.so
[data=copy]
qnxwatch
"""


def test_valid_buildfile_passes(tmp_path):
    report = check_buildfile(_write(tmp_path, VALID))
    assert report.ok, report.summary()
    assert report.bootfile == "aarch64le"
    assert report.has_script
    assert "qnxwatch" in report.files


def test_scaffold_buildfile_passes(tmp_path):
    template = os.path.join(REPO, "src", "qnxdev", "templates",
                            "buildfile-aarch64le.bld")
    text = open(template, encoding="utf-8").read()
    text = text.replace("{{PROJECT}}", "qnxwatch")
    report = check_buildfile(_write(tmp_path, text))
    assert report.ok, report.summary()


def test_missing_virtual_is_error(tmp_path):
    bad = VALID.replace("[virtual=aarch64le,raw] ", "")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("virtual" in e.message for e in report.errors)


def test_missing_procnto_is_error(tmp_path):
    bad = VALID.replace("PATH=/proc/boot LDQNX=/proc/boot/ldqnx-64.so.2 "
                        "procnto-smp-instr -vv",
                        "PATH=/proc/boot procnto2 -vv")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("procnto" in e.message for e in report.errors)


def test_bare_virtual_without_bootfile_is_error(tmp_path):
    # mkifs reads the text after '=' as the bootfile name, so
    # [virtual=aarch64le] makes it look for 'aarch64le.boot'.
    bad = VALID.replace("[virtual=aarch64le,raw]", "[virtual=aarch64le]")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("bootfile" in e.message for e in report.errors)


def test_missing_startup_is_error(tmp_path):
    bad = VALID.replace("    startup-qemu-virt\n", "")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("startup-" in e.message for e in report.errors)


def test_unknown_attribute_is_error(tmp_path):
    bad = VALID.replace("[data=copy]", "[data=copy frobnicate=1]")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("frobnicate" in e.message for e in report.errors)


def test_two_bracket_groups_is_error(tmp_path):
    bad = VALID.replace("[type=link] /tmp=/dev/shmem",
                        "[uid=0] [gid=0] /tmp")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("multiple [..] groups" in e.message for e in report.errors)


def test_unclosed_brace_is_error(tmp_path):
    bad = VALID.replace("}\n\n[type=link]", "\n\n[type=link]")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("unclosed" in e.message for e in report.errors)


def test_glued_hash_is_error(tmp_path):
    bad = VALID.replace('display_msg "starting"',
                        'display_msg "starting"#comment')
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("'#'" in e.message for e in report.errors)


def test_bad_perms_is_error(tmp_path):
    bad = VALID.replace("libc.so", "[perms=999] libc.so")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("perms" in e.message for e in report.errors)


def test_boolean_attr_without_sign_is_error(tmp_path):
    bad = VALID.replace("[+script]", "[script]")
    report = check_buildfile(_write(tmp_path, bad))
    assert not report.ok
    assert any("script" in e.message for e in report.errors)


def test_missing_libc_is_warning_not_error(tmp_path):
    bad = VALID.replace("libc.so\n", "")
    report = check_buildfile(_write(tmp_path, bad))
    assert report.ok  # warnings only
    assert any("libc.so" in w.message for w in report.warnings)


def test_missing_file_is_error(tmp_path):
    report = check_buildfile(str(tmp_path / "nope.bld"))
    assert not report.ok
    assert any("cannot read" in e.message for e in report.errors)
