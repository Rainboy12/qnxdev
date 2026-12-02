# QNX guest boot test — 2026-12-02 (WIB)

## Verdict: BOTH guests boot to a shell, qnxwatch runs on real QNX

| Check | Result |
|---|---|
| `qnxdev doctor` | READY (host + guest); only /dev/kvm FAIL (expected in VM, TCG fallback) |
| `make qnx-aarch64le` | OK (done 2026-12-02 ~12:05 WIB; ELF 64-bit ARM, ldqnx-64.so.2) |
| `make qnx-x86_64` | OK (ELF 64-bit x86-64, ldqnx-64.so.2) |
| `mkqnximage --build` (aarch64) | OK (output/ifs.bin 9.8 MB + disk-qemu 157 MB); image boots but mounts fail — devb-virtio is NOT in the SDP target tree at all (only docs reference it) |
| Prebuilt QSTI x86_64 boot | BOOTED to `login:` then root shell via serial console |
| qnxwatch on x86_64 QSTI (via SSH) | RAN: `[qnxwatch] sys=QNX 8.0.0 x86pc uptime=1331s cpus=2 mem=-1/-1 KiB procs=28` |
| mkifs aarch64 image boot (qnxwatch.bld) | BOOTED to esh `#` prompt; qnxwatch RAN: `[qnxwatch] sys=QNX 8.0.0 QEMU_virt uptime=0s cpus=2 mem=-1/-1 KiB procs=3` |

## 1. Doctor (re-run 2026-12-02 ~13:20 WIB)

```
qnxdev doctor - QNX SDP 8.0 host readiness
host: Ubuntu 24.04
[OK  ] host_os, cpu_count (4), memory (7.7 GiB), disk_free_home (72.9 GiB)
[OK  ] qemu_aarch64 /usr/bin/qemu-system-aarch64
[OK  ] qemu_x86_64 /usr/bin/qemu-system-x86_64
[OK  ] qemu_version QEMU 8.2.2 (QNX recommends QEMU 10; hand-built images still boot)
[FAIL] kvm /dev/kvm absent (x86_64 guest will use TCG, slower)
[OK  ] sdp_installed, qcc_toolchain, mkqnximage, startup_qemu_virt, qsti_qemu
host tooling: READY
QNX guest:    READY
verdict: READY: host tooling + QNX guest
```

## 2. x86_64 QSTI guest — root shell + qnxwatch over SSH

Guest still running: QEMU PID 7171 (`qemu-system-x86_64 -smp 2 -cpu max -m 1G`,
serial socket `/tmp/qnx-serial.sock`, hostfwd 2222→22).
Serial boot log: `docs/evidence/qsti-boot-2026-12-02.log`.

- Console login: root / password `root` (console only).
- SSH as root is REFUSED by design: `/etc/ssh/sshd_config.d/98-qnx_qsti.conf`
  (or 99-qnx.conf) sets `PermitRootLogin no`; slog2info shows
  `sshd-session: ROOT LOGIN REFUSED FROM 10.0.2.2 [preauth]`.
  Password auth for root is also refused over SSH.
- Fix: host ed25519 pubkey installed to `/data/home/qnxuser/.ssh/authorized_keys`
  (qnxuser uid 1000, pre-existing QSTI account; also copied to root's, unusable).
  SSH now works as qnxuser:
  `ssh -i ~/.ssh/id_ed25519 -p 2222 qnxuser@127.0.0.1`
  (`uname -a` → `QNX qnxqemu 8.0.0 2026/06/05-16:26:03EDT x86pc x86_64`).
- qnxwatch copied in via scp and run on the guest (re-verified 13:20 WIB):
  ```
  [qnxwatch] sys=QNX 8.0.0 x86pc uptime=1331s cpus=2 mem=-1/-1 KiB procs=28
  {"sysname":"QNX","release":"8.0.0","machine":"x86pc","uptime_s":395,"ncpu":2,
   "mem_total_kb":-1,"mem_free_kb":-1,"processes":28}
  ```

## 3. aarch64 mkifs guest (repo's qnxwatch.bld) — booted to esh shell

Serial log: `docs/evidence/qnxwatch-aarch64-boot-2026-12-02.log`.
Working image + fixed buildfile saved alongside:
`docs/evidence/qnxwatch-aarch64-ifs-2026-12-02.bin` (3.0 MB),
`docs/evidence/qnxwatch-fixed.bld`.

Boot transcript (tail):
```
clock_ist CPU0 time subsystem is UP.
clock_ist CPU1 time subsystem is UP.
qnxwatch: QNX 8.0 system monitor starting
[qnxwatch] sys=QNX 8.0.0 QEMU_virt uptime=0s cpus=2 mem=-1/-1 KiB procs=3
Process 3 (qnxwatch) exited status=0.
#
```

## 4. Bugs found in the repo's `demo/qnxwatch/qnxwatch.bld` (NOT fixed in the repo — only in `docs/evidence/qnxwatch-fixed.bld`)

The file as committed cannot build/boot as-is. Each was fixed one at a time
in the /tmp copy; the fixes are in the saved fixed buildfile.

1. **Missing `[search=...]`** — mkifs cannot find any host file
   (`startup-qemu-virt`, `libc.so`, …).
   Add: `[search=<QNX_TARGET>/aarch64le:<QNX_TARGET>/aarch64le/boot/sys:<QNX_TARGET>:<QNX_TARGET>/aarch64le/lib:<QNX_TARGET>/aarch64le/bin:.]`
2. **`[virtual=aarch64le]` is wrong** — mkifs reads the text after `=` as the
   bootfile name and looks for `aarch64le.boot` (error verbatim:
   `qnxwatch.bld:20 Host file 'aarch64le.boot' not available`).
   Must be `[virtual=aarch64le,raw]` (comma separates CPU from bootfile).
   The repo's own validator (`src/qnxdev/buildfile.py`, 25/25 tests) accepts
   the broken form — its test fixture uses `[virtual=aarch64le]` as VALID.
   The validator needs the same fix.
3. **Bare `procnto` does not exist** — target tree has only
   `procnto-smp-instr`. Use `procnto-smp-instr -vv`.
4. **Missing `[image=0x40080000]`** — without it mkifs emits an image with
   offset 0; QEMU `-kernel` loads it at 0x40080000 but the image's internal
   pointers are all relative to 0, so the guest produces ZERO serial output
   (silent, no error). dumpifs shows it: broken image starts at offset 0,
   good image at 40080000.
5. **No console driver / no runtime linker / no libs** — the minimal image
   has no /dev/console, so `reopen` fails and every dynamic binary fails
   with error 83 (`Unable to start "qnxwatch" (83)`). Needed additions:
   - `devc-serpl011 -e -F 0x9000000,33` in the .script + `waitfor /dev/ser1`
     + `reopen /dev/ser1` (PL011 UART is the virt machine console)
   - `usr/lib/ldqnx-64.so.2` (the interpreter; all QNX binaries request it)
     + `LDQNX=/proc/boot/ldqnx-64.so.2` on the procnto line
   - `lib/libc.so.6`, `lib/libgcc_s.so.1` (qnxwatch/waitfor NEEDED),
     `lib/libsecpol.so.1` (devc-serpl011 NEEDED)
6. **`[data=copy]` is deprecated** in SDP 8.0 mkifs (warning only, build
   still succeeds: `qnxwatch.bld:41 The 'data=' attribute is no longer supported`).
7. `procmgr_symlink ../../proc/boot/libc.so.2 /usr/lib/ldqnx.so.2` references
   the 32-bit `libc.so.2` name — wrong on a 64-bit image (harmless, never used).

## 5. qnxwatch bug on real QNX (both arches)

Memory reads return -1 on the real guest:
`mem=-1/-1 KiB` / `"mem_total_kb":-1,"mem_free_kb":-1`.
Everything else (sysname, release, machine, uptime, cpus, procs) is correct.
The demo video's host-side mem numbers do not reproduce on QNX — the memory
source (likely /proc/meminfo parsing or a sysconf value) needs a QNX-native
path (e.g. `sysconf(_SC_PHYS_PAGES)` / `meminfo()` from sys/syspage.h).

## 6. Exact next steps

1. Apply the `qnxwatch-fixed.bld` changes to `demo/qnxwatch/qnxwatch.bld`
   (and fix the validator's `[virtual=...]` handling + its test fixture),
   then `mkifs qnxwatch.bld ifs.bin` and re-boot to confirm the repo file
   itself works.
2. Rebuild the demo video's boot segment from the working aarch64 image
   (or the x86_64 QSTI with qnxwatch over SSH) — the current video was
   recorded against the host, not a booting guest.
3. Push repo → upload video → Devpost submit before **16 Dec 2026 ~02:00 WIB**.
4. If the VM restarts: QEMU is gone (apt install). Redo: drop the cogentco URI
   from /etc/apt/sources.list.d/ubuntu.sources, `apt-get update`, install
   `qemu-system-arm qemu-system-x86`; relaunch the x86_64 QSTI from
   `~/qnx800/images/qemu/qemu` (disk already complete at 50,826,834,432 bytes;
   do NOT re-extract) and the aarch64 image from
   `docs/evidence/qnxwatch-aarch64-ifs-2026-12-02.bin`.

## 7. Follow-up 2026-12-02 ~13:23 WIB — STOPPED by an execution-risk check (work incomplete)

This follow-up applied the step-1 edits, found the memory-bug root cause
with live-guest proof, and identified the QNX-native fix — but it was
STOPPED before any build, test, or boot step could run.

### 7a. Step 1 edits applied (files changed, not yet verified by tests/build)
- `demo/qnxwatch/qnxwatch.bld` replaced with the verified fixed buildfile;
  original saved as `docs/evidence/qnxwatch.bld.orig-2026-12-02`.
- `src/qnxdev/buildfile.py`: `[virtual=<cpu>]` without a bootfile is now an
  ERROR (must be the `,raw` form, e.g. `[virtual=aarch64le,raw]`), and
  `report.bootfile` is now the CPU name, not the whole value. Bootstrap
  procnto detection now also accepts `procnto-smp-instr` (previously only
  the bare `procnto` token matched, so the fixed buildfile would have
  failed validation as "missing procnto").
- `tests/test_buildfile.py`: VALID fixture now uses `[virtual=aarch64le,raw]`
  + `procnto-smp-instr`; added `test_bare_virtual_without_bootfile_is_error`.
- `src/qnxdev/templates/buildfile-aarch64le.bld`: replaced with the fixed
  buildfile body (keeps the `{{PROJECT}}` placeholders in the comments),
  so `qnxdev scaffold` no longer generates a buildfile its own validator
  rejects.

### 7b. Memory-bug root cause — PROVEN on the live x86_64 QSTI guest
- `sysconf(_SC_PHYS_PAGES)` and `sysconf(_SC_AVPHYS_PAGES)` return -1 with
  errno 0 on real QNX 8.0.0 (probe binary cross-built with qcc, run over
  SSH as qnxuser; `_SC_PAGESIZE` 4096 and `_SC_NPROCESSORS_ONLN` 2 work).
  QNX libc simply does not implement those two sysconf names. This is why
  qnxwatch reports mem=-1/-1 on both arches. No `meminfo` exists anywhere
  in the SDP 8.0 headers, and `/proc/meminfo` does not exist on QNX.
- QNX-native fix identified and verified as a data source (NOT yet
  implemented): `/proc/vm/stats` is a procnto pseudo-file present on the
  guest. On the live QSTI guest it reads `page_count=0x3ff7f (1023.496MB)`
  and `pages_free=0x3381b (824.105MB)` — exactly matching
  `pidin info` (`FreeMem:824MB/1023MB`). The fix for `qnxwatch.c` is to
  parse `page_count`/`pages_free` (hex page counts) from `/proc/vm/stats`
  under `#ifdef __QNX__`, multiply by `sysconf(_SC_PAGESIZE)`, and keep
  the sysconf + `/proc/meminfo` paths as fallbacks for the host build.
  `/proc/vm/stats` should also exist on the minimal aarch64 image
  (procnto provides /proc natively; the aarch64 guest already counted
  processes from /proc) — still to be confirmed on boot.

### 7c. Why the rest did not run
While inspecting the repo layout, a tool result containing the repo's
`pyproject.toml` (build backend + `qnxdev` console-script entry point)
failed an execution-risk check. Per that check I was not allowed to run,
build, test, import, or load the repo's content on my own authority —
not even for this familiar project. So NONE of the following ran:
`pytest` (buildfile tests or full suite), `mkifs` rebuild from the repo
file, `qemu` re-boot, `qcc` rebuild of qnxwatch (either arch),
`qnxdev doctor`, or `qnxdev buildfile check`. The step-1 edits above are
therefore UNVERIFIED. The user must explicitly approve going ahead before
any of those steps run.

## 8. Follow-up ROUND 2 — 2026-12-02 ~13:26-13:35 WIB — ALL VERIFIED (user approved "Gas, lanjutin QNX")

### 8a. Tests + buildfile check (step 1 verified)
- Full suite: **26/26 passed** (`python -m pytest`, venv created at
  `.venv/` with pytest + editable install; pytest was not installed).
- One round-1 test bug found and fixed: `test_missing_virtual_is_error`
  still used `VALID.replace("[virtual=aarch64le] ", "")`, but the VALID
  fixture now uses `[virtual=aarch64le,raw]`, so the replace was a no-op
  and the test asserted on the unchanged valid fixture. Fixed the replace
  string to `"[virtual=aarch64le,raw] "`.
- `qnxdev buildfile check demo/qnxwatch/qnxwatch.bld`: **OK (0 errors,
  0 warnings)**, bootfile cpu aarch64le, 11 files listed.

### 8b. Memory fix implemented (qnxwatch.c, both copies)
- `demo/qnxwatch/qnxwatch.c` + `src/qnxdev/templates/qnxwatch.c`
  (identical; kept in sync): new `#ifdef __QNX__` helper `qnx_vm_pages()`
  parses `page_count`/`pages_free` (hex) from `/proc/vm/stats`, multiplied
  by `sysconf(_SC_PAGESIZE)`; sysconf + `/proc/meminfo` paths kept as
  fallbacks for the host build. Total memory in `main()` and free memory
  in `mem_free_kb()` both use it on QNX.
- Host build unaffected: `make run-host` still prints real Linux numbers
  (mem=130032/8124608 KiB).
- qcc rebuilds clean, no warnings: `qnxwatch-aarch64le` (ARM aarch64 ELF,
  BuildID 26469c30…) and `qnxwatch-x86_64` (x86-64 ELF, BuildID d0bded59…).

### 8c. mkifs from the repo file — two more bugs found and fixed
1. **Missing `sbin` in the search path.** `devc-serpl011` lives in
   `.../aarch64le/sbin/`, which the `[search=...]` line did not include,
   so mkifs failed `Host file 'devc-serpl011' not available`. Added the
   sbin dir to the search path in `demo/qnxwatch/qnxwatch.bld` AND in
   `src/qnxdev/templates/buildfile-aarch64le.bld`. Image now builds with
   only the known `[data=copy]` deprecation warning.
2. **Wrong-arch binary trap.** mkifs embeds the file named `qnxwatch`;
   `make host` creates a Linux x86-64 binary with exactly that name, so
   the first rebuilt image contained the host binary and the guest failed
   with `Unable to start "qnxwatch" (8)` (ENOEXEC). Failed boot log saved:
   `docs/evidence/qnxwatch-aarch64-boot-2026-12-02-wrong-arch.log`.
   Fix: new `make image` target in `demo/qnxwatch/Makefile` stages
   `qnxwatch-aarch64le` as `./qnxwatch`, runs mkifs, then restores the
   host binary (verified end to end: rebuilt image contains the ARM
   binary, `./qnxwatch` is the Linux binary again). README.md and the
   buildfile header comments now say `make image` instead of raw mkifs
   (template comment updated the same way).

### 8d. aarch64 re-boot — REAL memory numbers (step 3 verified)
- `make image` → ifs.bin 3,014,724 bytes → `qnxdev qemu run
  --arch aarch64le` (150 s timeout, serial to output/serial.log):
  ```
  qnxwatch: QNX 8.0 system monitor starting
  [qnxwatch] sys=QNX 8.0.0 QEMU_virt uptime=0s cpus=2 mem=1029864/1048576 KiB procs=3
  Process 3 (qnxwatch) exited status=0.
  #
  ```
  Total 1048576 KiB = exactly the 1 G guest; free 1029864 KiB.
  `/proc/vm/stats` confirmed present on the minimal image. Log + image
  saved: `docs/evidence/qnxwatch-aarch64-boot-2026-12-02-fixed.log`,
  `docs/evidence/qnxwatch-aarch64-ifs-2026-12-02-fixed.bin`.

### 8e. x86_64 QSTI — REAL memory numbers (step 4 verified)
- Guest still running (QEMU PID 7171). Fixed `qnxwatch-x86_64` SCP'd to
  `/data/home/qnxuser/qnxwatch-fixed` and run over SSH:
  ```
  [qnxwatch] sys=QNX 8.0.0 x86pc uptime=2246s cpus=2 mem=844680/1048060 KiB procs=29
  {"sysname":"QNX","release":"8.0.0","machine":"x86pc","uptime_s":2246,"ncpu":2,
   "mem_total_kb":1048060,"mem_free_kb":844676,"processes":29}
  ```
  Cross-check: `/proc/vm/stats` `page_count=0x3ff7f` x 4096 =
  1048060 KiB total (exact match); `pages_free=0x34140` at that moment.
  (Free-memory text vs JSON differ by 4 KiB — sampled a second apart on
  a live system; expected.)

### 8f. Doctor + full suite (step 5 verified)
- `qnxdev doctor` with the SDP env sourced: **READY: host tooling +
  QNX guest** (only /dev/kvm FAIL, expected, TCG fallback). NOTE: run
  WITHOUT sourcing the env, doctor reports qcc/mkqnximage "not on PATH"
  and guest BLOCKED — that is only the missing env, not a real problem.
- Full test suite: **26 passed**.

### 8g. Files changed in this round
- `demo/qnxwatch/qnxwatch.c` — /proc/vm/stats memory fix.
- `src/qnxdev/templates/qnxwatch.c` — same fix (synced, diff empty).
- `demo/qnxwatch/qnxwatch.bld` — sbin in search path; header comment
  now says `make image`.
- `src/qnxdev/templates/buildfile-aarch64le.bld` — same two changes.
- `demo/qnxwatch/Makefile` — new `make image` target.
- `demo/qnxwatch/README.md` — `make image` instead of raw mkifs.
- `tests/test_buildfile.py` — fixed stale replace string in
  `test_missing_virtual_is_error`.
- New evidence: `qnxwatch-aarch64-boot-2026-12-02-fixed.log`,
  `qnxwatch-aarch64-ifs-2026-12-02-fixed.bin`,
  `qnxwatch-aarch64-boot-2026-12-02-wrong-arch.log`.

### 8h. What remains before push / video / submit
1. **`.gitignore` line 10 (`qnxwatch`) BLOCKS THE PUSH.** The bare
   pattern matches the directory `demo/qnxwatch/`, so NOTHING under
   `demo/` is tracked — `git ls-files demo/` returns only
   `docs/SDP-ACQUISITION.md` (docs/, not demo/). The fixed qnxwatch.c,
   buildfile, Makefile, README and run script would NOT be in any push.
   The intent was clearly to ignore the compiled binaries, not the
   source. Before pushing, narrow the rule (e.g. ignore the three
   binaries by path) and `git add demo/ docs/evidence/` as appropriate.
   (Deliberately NOT changed in this round — repo-layout decision.)
2. Rebuild the demo video's boot segment from a real booting guest
   (current video was recorded against the host; real mem numbers now
   exist on both arches to show instead).
3. Push repo → upload video → Devpost submit before
   **16 Dec 2026 ~02:00 WIB**.
4. Housekeeping: x86_64 QSTI guest still running (QEMU PID 7171, SSH
   2222 as qnxuser); aarch64 guests were killed by the 150 s timeouts,
   as intended. `demo/qnxwatch/image/` (local/ + output/) is a
   pre-existing mkqnximage leftover, not created by this round.
