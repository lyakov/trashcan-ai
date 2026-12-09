# Phase 0: Pre-flight (on macOS)

**Goal:** Record what the machine is, get a verified Omarchy installer onto a USB stick, and line up the physical setup.
**Where:** The Mac Pro itself, still running macOS Monterey.
**Time:** About 30 minutes plus download time.
**Point of no return:** None yet. Nothing here changes the Mac.

---

## 0.1 Record the hardware

**Why:** Once macOS is gone, the easiest way to see the firmware (Boot ROM) version and the exact hardware list goes with it. Apple only ships Mac Pro firmware updates inside macOS installers, so the firmware you have now is the firmware you will keep. Monterey carries the last one for this model.

Open **Terminal** on the Mac and run:

```bash
system_profiler SPHardwareDataType SPDisplaysDataType SPStorageDataType \
  SPNetworkDataType SPPCIDataType > ~/Desktop/macpro-hardware.txt
open ~/Desktop/macpro-hardware.txt
```

Check for these lines and note them in `docs/hardware.md` later (or email the file to yourself):

| Item | Expected |
|---|---|
| Model Identifier | `MacPro6,1` |
| Processor | 12-Core Intel Xeon E5, 2.7 GHz |
| Memory | 64 GB |
| Boot ROM Version | Record it |
| Graphics | 2 x AMD FirePro D700, 6 GB each |
| Storage | APPLE SSD SM1024G (PCIe, AHCI) |

**About the SSD:** The SM1024G is Apple's PCIe SSD that uses the AHCI protocol, not NVMe. Linux handles it with the standard `ahci` driver, so no special steps are needed.

---

## 0.2 Download the Omarchy ISO

1. Go to **omarchy.org** and download the current **x86_64** ISO (4.6 at the time of writing). Do not use the aarch64 image; that is for ARM machines.
2. Open the matching release on **github.com/basecamp/omarchy/releases** and copy the published **SHA256** for that ISO.

**Why the checksum:** A corrupted download can install fine and then fail in strange ways later. Checking the hash takes 30 seconds and rules that out.

```bash
cd ~/Downloads
shasum -a 256 omarchy-*.iso
```

The output must match the release page exactly. If it doesn't, download again.

---

## 0.3 Write the USB stick

**You need:** A USB stick of 16 GB or more. Everything on it will be erased.

1. Plug in the USB stick and find its device name:

   ```bash
   diskutil list
   ```

   Look for an entry marked **(external, physical)** whose size matches the stick, for example `/dev/disk4`. **Double-check this.** Writing to the wrong disk erases it.

2. Unmount it and write the ISO. Replace `N` with your disk number, and note the `r` in `rdiskN` (raw device, much faster):

   ```bash
   diskutil unmountDisk /dev/diskN
   sudo dd if=~/Downloads/omarchy-<version>.iso of=/dev/rdiskN bs=4m
   ```

   `dd` shows no progress by default. Press **Ctrl+T** to see how much has been written. Expect several minutes.

3. When it finishes:

   ```bash
   diskutil eject /dev/diskN
   ```

   If macOS pops up "The disk you inserted was not readable", click **Ignore**. That is normal for a Linux USB.

**Alternative:** balenaEtcher does the same thing with a GUI and verifies the write for you.

---

## 0.4 Physical setup

| Item | Recommendation | Why |
|---|---|---|
| Network | Ethernet cable into one of the two built-in ports | Wired works out of the box; Broadcom Wi-Fi is the most likely thing to misbehave |
| Keyboard | Wired USB keyboard for the install | Bluetooth keyboards may not work in the boot picker or the installer. On an Apple keyboard, **Option** is the boot key and **Cmd** acts as **Super** in Omarchy |
| Monitor | HDMI port first | If you get no picture at the boot picker, try another port; only some ports are driven before the OS loads |
| Router | Plan a DHCP reservation for the Mac Pro's Ethernet MAC address | A stable IP makes the API, SSH and Open WebUI addresses stable |

---

## Exit criteria

- [ ] Hardware report saved, Boot ROM version recorded
- [ ] ISO SHA256 matches the release page
- [ ] USB stick written and ejected
- [ ] Ethernet, wired keyboard and monitor connected

Next: [Phase 1: Install Omarchy](01-install-omarchy.md)
