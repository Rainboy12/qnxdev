# Getting QNX SDP 8.0 (free, non-commercial) - the one browser step

Everything in this repo runs without the SDP, but cross-compiling for a
QNX target (`qcc`), building a bootable image (`mkifs` / `mkqnximage`),
and booting a real QNX 8.0 guest all need QNX SDP 8.0. There is no
public direct download: the SDP is gated behind a free myQNX account.
This is a browser task (account creation + license request + download);
no CLI or API route exists.

## Steps (browser, ~15 minutes)

1. Open https://www.qnx.com/getqnx (redirects to the QNX Everywhere page).
2. Create a myQNX account with the Gmail `rainboyairdrop@gmail.com`
   (or sign in if the account already exists).
3. Request the free non-commercial QNX SDP 8.0 license ("QNX Everywhere")
   and deploy it to yourself in the myQNX account.
4. In the myQNX Download Center, download **QNX Software Center 2.0
   for Linux Hosts** (download group
   https://www.qnx.com/download/group.html?programid=29178).
5. Install the QNX Software Center, sign in with the myQNX account.
6. In the QNX Software Center click **Add Installation** and install:
   - **QNX Software Development Platform 8.0** - package `com.qnx.qnx800`
     (default location `~/qnx800`).
   - **QNX SDP 8.0 Quick Start Target Image for QEMU** - package
     `com.qnx.qnx800.quickstart.qemu` (lands in `~/qnx800/images/qemu`).
   - **QEMU Virtualization Drivers (Startup)** - package
     `com.qnx.qnx800.target.qemuvirt` (provides
     `~/qnx800/target/qnx/aarch64le/boot/sys/startup-qemu-virt`).
7. Verify on the host:
   ```sh
   qnxdev doctor          # all qnx-guest checks should turn OK
   source ~/qnx800/qnxsdp-env.sh
   qcc -V gcc_ntoaarch64le --version
   ```

## First boot after the SDP is installed

Fastest path (prebuilt image, no build needed):

```sh
source ~/qnx800/qnxsdp-env.sh
cd ~/qnx800/images/qemu/qemu
./unpack_qemu_image.sh     # unpacks the QSTI archives
mkqnximage --run           # boots the QNX Developer Desktop in QEMU
```

Hand-built image with the qnxwatch demo:

```sh
source ~/qnx800/qnxsdp-env.sh
mkqnximage --type=qemu --arch=aarch64le --hostname=qnxdev \
    --clean --build --noprompt --ssh-ident=~/.ssh/id_ed25519.pub
# then, from the image directory:
qnxdev qemu run --arch aarch64le --image output/ifs.bin \
    --disk output/disk-qemu.vmdk
ssh -p 2222 root@localhost
```

Cross-compile qnxwatch and copy it onto the running target:

```sh
source ~/qnx800/qnxsdp-env.sh
cd demo/qnxwatch
make qnx-aarch64le
scp -P 2222 qnxwatch-aarch64le root@localhost:/tmp/qnxwatch
ssh -p 2222 root@localhost /tmp/qnxwatch --once
```

## Notes

- Supported development hosts (SDP 8.0.5 release notes): Ubuntu Desktop
  24.04 / 22.04 LTS or RHEL 9, 64-bit x86_64. QNX SDP does not support
  ARM hosts or macOS.
- QNX recommends QEMU 10 for the QSTI; this repo was verified with the
  Ubuntu 24.04 QEMU 8.2.2 for the host tooling and the aarch64
  smoke test. If the QSTI misbehaves on QEMU 8.2, build QEMU 10 from
  source per the QSTI guide.
- The license is free for non-commercial use; nothing in this flow
  costs money.
