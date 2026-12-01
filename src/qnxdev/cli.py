"""qnxdev CLI - QNX 8.0 Developer Toolkit (host tools).

Usage:
  qnxdev doctor [--json]
  qnxdev buildfile check <file>
  qnxdev scaffold <name> [--arch aarch64le] [--dest DIR]
  qnxdev qemu check
  qnxdev qemu run --arch aarch64le --image <ifs.bin> [--disk <vmdk>]
                  [--ssh-port 2222] [--memory 1G] [--dry-run]
  qnxdev --version
"""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .buildfile import check_buildfile
from .doctor import doctor, render_json, render_text
from .qemu import (QEMU_AARCH64, build_aarch64_cmd, check_image,
                   qemu_available, run_qemu)
from .scaffold import scaffold


def _cmd_doctor(args) -> int:
    report = doctor()
    print(render_json(report) if args.json else render_text(report))
    return 0 if report["host_tooling_ready"] else 1


def _cmd_buildfile_check(args) -> int:
    report = check_buildfile(args.file)
    print(report.summary())
    return 0 if report.ok else 1


def _cmd_scaffold(args) -> int:
    dest = args.dest or args.name
    try:
        created = scaffold(args.name, dest, arch=args.arch)
    except ValueError as exc:
        print(f"qnxdev scaffold: {exc}", file=sys.stderr)
        return 2
    print(f"scaffolded '{args.name}' (QNX 8.0, {args.arch}) in {dest}/")
    for path in created:
        print(f"  created {os.path.relpath(path)}")
    print("next: cd", dest, "&& make run-host   # host simulation smoke test")
    print("      qnxdev buildfile check", f"{args.name}.bld")
    return 0


def _cmd_qemu_check(args) -> int:
    info = qemu_available()
    ok = True
    for arch, entry in info.items():
        if entry["path"]:
            print(f"OK   {arch}: {entry['binary']} {entry['version'] or ''}"
                  f" ({entry['path']})")
        else:
            ok = False
            print(f"MISS {arch}: {entry['binary']} not found")
    if ok:
        print("note: QNX recommends QEMU 10 for the QSTI; "
              "QEMU >= 8 boots hand-built mkqnximage images.")
    return 0 if ok else 1


def _cmd_qemu_run(args) -> int:
    if args.arch != "aarch64le":
        print("QNX 8.0 x86_64 guests are booted with the SDP tool "
              "mkqnximage --run (see the QSTI for QEMU guide):\n"
              "  source ~/qnx800/qnxsdp-env.sh\n"
              "  cd ~/qnx800/images/qemu/qemu\n"
              "  mkqnximage --run")
        print("qnxdev qemu run currently generates the verified command "
              "line for aarch64le only.")
        return 2
    problems = check_image(args.image, args.disk)
    if problems:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        return 1
    out_dir = os.path.join(os.path.dirname(os.path.abspath(args.image)),
                           "output")
    os.makedirs(out_dir, exist_ok=True)
    cmd = build_aarch64_cmd(args.image, disk=args.disk,
                            ssh_port=args.ssh_port,
                            http_port=args.http_port,
                            memory=args.memory, smp=args.smp,
                            out_dir=out_dir)
    if args.dry_run:
        print(" ".join(cmd))
        return 0
    print(f"booting QNX 8.0 aarch64le image {args.image}")
    print("guest SSH: ssh -p "
          f"{args.ssh_port} root@localhost  (Ctrl-C to stop QEMU)")
    return run_qemu(cmd)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="qnxdev",
        description="QNX 8.0 Developer Toolkit - host tools for QNX SDP 8.0 "
                    "(buildfile checks, scaffolding, QEMU launch, "
                    "host readiness).")
    p.add_argument("--version", action="version",
                   version=f"%(prog)s {__version__} (targets QNX SDP 8.0)")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help="check host readiness for QNX 8.0 dev")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=_cmd_doctor)

    b = sub.add_parser("buildfile", help="mkifs buildfile tools")
    bs = b.add_subparsers(dest="buildfile_cmd", required=True)
    bc = bs.add_parser("check", help="validate a mkifs buildfile")
    bc.add_argument("file")
    bc.set_defaults(func=_cmd_buildfile_check)

    s = sub.add_parser("scaffold",
                       help="generate a QNX 8.0 aarch64le project skeleton")
    s.add_argument("name")
    s.add_argument("--arch", default="aarch64le")
    s.add_argument("--dest", default=None)
    s.set_defaults(func=_cmd_scaffold)

    q = sub.add_parser("qemu", help="QEMU tools for QNX 8.0 guests")
    qs = q.add_subparsers(dest="qemu_cmd", required=True)
    qc = qs.add_parser("check", help="check QEMU binaries")
    qc.set_defaults(func=_cmd_qemu_check)
    qr = qs.add_parser("run", help="boot a QNX 8.0 image under QEMU")
    qr.add_argument("--arch", default="aarch64le")
    qr.add_argument("--image", required=True)
    qr.add_argument("--disk", default=None)
    qr.add_argument("--ssh-port", type=int, default=2222)
    qr.add_argument("--http-port", type=int, default=8000)
    qr.add_argument("--memory", default="1G")
    qr.add_argument("--smp", type=int, default=2)
    qr.add_argument("--dry-run", action="store_true")
    qr.set_defaults(func=_cmd_qemu_run)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
