# qnxdev — QNX 8.0 Developer Toolkit

Host tools for QNX SDP 8.0 development: validate `mkifs` buildfiles,
scaffold QNX 8.0 projects, launch QNX guests under QEMU, and check host
readiness — all from a Linux host, with no SDP install required to run
the tool itself.

Built for the **QNX Global Hackathon** (Devpost), category
**Developer Tooling & Host Tools**. Targets **QNX SDP 8.0**
(QNX Everywhere, free non-commercial license). Demo guest target:
**aarch64le, QEMU `virt` machine**.

## What it does

| Command | What it does |
|---|---|
| `qnxdev doctor [--json]` | Checks host readiness for QNX 8.0 dev: OS, CPU/RAM/disk, QEMU version, SDP install, `qcc`, `mkqnximage`, `startup-qemu-virt`, QSTI. Reports two levels: host-tooling ready vs QNX-guest ready. |
| `qnxdev buildfile check <file>` | Validates a `mkifs` buildfile against the documented grammar: attribute names, `[virtual=...]` bootfile, `.bootstrap` (startup + `procnto`), `.script`, `[type=link]` syntax, brace balance, `perms`/`uid` formats. Errors and warnings with line numbers. |
| `qnxdev scaffold <name>` | Generates a QNX 8.0 aarch64le project: `qnxwatch` demo app (POSIX C), `mkifs` buildfile, `qcc` Makefile, QEMU launcher. |
| `qnxdev qemu check` | Verifies the QEMU binaries QNX guests need. |
| `qnxdev qemu run --arch aarch64le --image <ifs.bin> [--disk <vmdk>] [--dry-run]` | Boots a QNX 8.0 aarch64le image under QEMU (`virt` machine, `cortex-a57`, TCG, virtio-blk/net/rng, SSH forwarded to localhost:2222). With no image it prints the exact `mkqnximage` command to build one. |

The guest demo, **qnxwatch**, is a tiny system-health monitor in portable
POSIX C: uptime, CPU count, total/free memory, process count, and `uname`
identity, as text or `--json`. It builds with host `gcc` (simulation) and
with `qcc -V gcc_ntoaarch64le` / `gcc_ntox86_64` for QNX targets. On a QNX
target `uname` reports `sysname=QNX`; on the Linux host it reports
`Linux` — that is how you tell the simulation apart from the real run.

## Quick start (no SDP needed)

```sh
pip install -e .            # or: PYTHONPATH=src python3 -m qnxdev ...
qnxdev doctor               # host readiness
qnxdev scaffold qnxwatch --dest demo/qnxwatch
qnxdev buildfile check demo/qnxwatch/qnxwatch.bld
cd demo/qnxwatch && make run-host     # builds + runs qnxwatch on Linux
```

## With the SDP installed (free QNX Everywhere license)

Getting the SDP needs one browser session (myQNX account + license +
QNX Software Center download); there is no public direct download.
Exact steps: [docs/SDP-ACQUISITION.md](docs/SDP-ACQUISITION.md).

```sh
source ~/qnx800/qnxsdp-env.sh
qnxdev doctor               # qnx-guest checks turn OK
cd demo/qnxwatch
make qnx-aarch64le          # cross-compile qnxwatch for QNX
mkqnximage --type=qemu --arch=aarch64le --hostname=qnxdev \
    --clean --build --noprompt --ssh-ident=~/.ssh/id_ed25519.pub
qnxdev qemu run --arch aarch64le --image output/ifs.bin \
    --disk output/disk-qemu.vmdk
ssh -p 2222 root@localhost
```

Fastest first boot (no build at all): the prebuilt Quick Start Target
Image — `mkqnximage --run` from `~/qnx800/images/qemu/qemu`
(package `com.qnx.qnx800.quickstart.qemu`).

## Verification (this repo, 1 Dec 2026, Ubuntu 24.04)

- `python3 -m pytest tests/ -q` — **25 passed**.
- `qnxdev doctor` — host tooling READY (Ubuntu 24.04, 4 CPUs, 7.7 GiB
  RAM, QEMU 8.2.2); QNX guest BLOCKED (no SDP — needs the browser step
  above). Full log: `docs/evidence/` in the submission notes.
- `qnxwatch` host run: `[qnxwatch] sys=Linux ... cpus=4
  mem=342452/8124612 KiB procs=14` plus `--json` output.
- QEMU aarch64 smoke test: a bare-metal UART hello booted on
  `qemu-system-aarch64 -machine virt -cpu cortex-a57` and printed
  `HELLO-QNXDEV qemu-aarch64 virt UART OK` — this proves the QEMU
  aarch64 `virt`-machine path the QNX image uses; it is not a QNX boot
  (a real QNX guest boot needs the SDP image).
- Demo video: `demo-video/qnxdev-demo-2026-12-01.mp4` (~80 s, < 3 min),
  rendered from the live terminal session above.

## Status / honesty notes

- The SDP itself is **not** in this repo and cannot be fetched by a
  script: it requires a myQNX account and license deployment in the
  browser. `qnxdev doctor` tells you exactly what is missing.
- The scaffolded `qnxwatch.bld` buildfile passes
  `qnxdev buildfile check` (0 errors, 0 warnings). A full `mkifs` boot
  test of that hand-written buildfile is still pending the SDP; the
  recommended first boot is the QSTI or `mkqnximage --build`.
- QEMU 10 is recommended by QNX for the QSTI; this host has QEMU 8.2.2
  (Ubuntu 24.04). Hand-built `mkqnximage` images boot on QEMU 8; if the
  QSTI misbehaves, build QEMU 10 per the QSTI guide.

## References

- QNX SDP 8.0 / QNX Everywhere: https://www.qnx.com/getqnx
- QSTI for QEMU Getting Started:
  https://www.qnx.com/developers/docs/qnxeverywhere/com.qnx.doc.target_images/topic/qsti_qemu/getting_started.html
- mkifs Utilities Reference:
  https://www.qnx.com/developers/docs/6.3.2/neutrino/utilities/m/mkifs.html
- "Making an OS Image" (buildfile grammar and examples):
  https://www.qnx.com/developers/docs/6.3.0SP3/neutrino/building/building_nto.html
- QEMU command line and `startup-qemu-virt` reference:
  [evaaliya/qnx-macos-qemu](https://github.com/evaaliya/qnx-macos-qemu)
  (Apache-2.0) — the verified `qemu-system-aarch64 -machine virt`
  invocation and the `com.qnx.qnx800.target.qemuvirt` package id.
- QNX Global Hackathon: https://qnx.devpost.com

## License

MIT — see [LICENSE](LICENSE).
