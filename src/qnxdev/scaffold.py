"""Project scaffolding: generate a QNX 8.0 aarch64le project skeleton.

The generated project (qnxwatch demo + mkifs buildfile + qcc Makefile +
QEMU launcher) is the fastest path from zero to a booting QNX 8.0 guest.
Everything it generates is validated by `qnxdev buildfile check` and by
the test suite; the only part that needs the SDP is the actual qcc
cross-compile and the mkifs/mkqnximage image build.
"""

from __future__ import annotations

import os
import shutil

from . import __version__

_TEMPLATES = ("qnxwatch.c", "buildfile-aarch64le.bld", "Makefile",
              "run-qemu-aarch64le.sh", "README-scaffold.md")


def scaffold(name: str, dest: str, arch: str = "aarch64le") -> list[str]:
    """Generate the project skeleton. Returns the list of files created."""
    if arch != "aarch64le":
        raise ValueError("scaffold v0.1 supports aarch64le only "
                         "(the QEMU virt target with the verified "
                         "startup-qemu-virt binary)")
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(dest, exist_ok=True)
    created = []
    mapping = {
        "qnxwatch.c": "qnxwatch.c",
        "buildfile-aarch64le.bld": f"{name}.bld",
        "Makefile": "Makefile",
        "run-qemu-aarch64le.sh": "run-qemu-aarch64le.sh",
        "README-scaffold.md": "README.md",
    }
    for template in _TEMPLATES:
        src = os.path.join(here, "templates", template)
        with open(src, encoding="utf-8") as fh:
            text = fh.read()
        text = text.replace("{{PROJECT}}", name).replace("{{VERSION}}",
                                                        __version__)
        out = os.path.join(dest, mapping[template])
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text)
        if out.endswith(".sh"):
            os.chmod(out, 0o755)
        created.append(out)
    return created
