# Phase 0: Pre-flight (on macOS)

**Goal:** Bring the firmware up to date, record what the machine is, get a verified Omarchy installer onto a USB stick, and line up the physical setup.
**Where:** The Mac Pro itself, still running macOS.
**Time:** 2 to 3 hours (mostly the Monterey upgrade) plus download time.
**Point of no return:** None yet. The Monterey upgrade changes macOS and the firmware, but Omarchy replaces macOS anyway.

---

## 0.0 Update the firmware through Monterey

**Why:** Apple only updates this Mac's firmware (Boot ROM) as part of a Big Sur or Monterey install. macOS versions before Big Sur never update it. The hardware report from 2026-12-08 shows this Mac on Mojave 10.14.6 with Boot ROM **132.0.0.0.0**, several years behind. Once Omarchy is installed, updating the firmware would mean reinstalling macOS first, so before the wipe is the cheap moment. Owners report the newer firmware fixes stability problems on this model, and this machine will run long, heavy loads.

**Requirement:** The Monterey installer only flashes the firmware when the original Apple SSD is installed. Yours is (APPLE SSD SM1024G), so the check passes.

1. On the Mac, open Apple's support article **"How to download and install macOS"** and use the **macOS Monterey** link. It opens the App Store page for the installer.
2. Download it and run **Install macOS Monterey**, installing over the current system. Plan for 1 to 2 hours and several restarts. Do not power off during the firmware stage (a grey screen or progress bar with no Apple logo is normal).
3. After it finishes, open **Apple menu > About This Mac > System Report > Hardware** and check **System Firmware Version** (Monterey's name for Boot ROM). **Expected:** a 4xx version (owners report 474 to 481), no longer 132.
4. Optional: run **Software Update** once more for any remaining Monterey 12.7.x update.

**If the installer says "A required firmware update could not be installed":** the Mac does not see the original Apple SSD as the internal drive. Stop and check before continuing.

---

## 0.1 Record the hardware

**Why:** Once macOS is gone, the easiest way to see the firmware version and the exact hardware list goes with it. Record them after the firmware update in 0.0, so the record shows the firmware you will keep.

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
| System Firmware Version (Boot ROM) | 4xx after step 0.0. Record it |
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

- [ ] Monterey installed and System Firmware Version shows 4xx (no longer 132)
- [ ] Hardware report saved, firmware version recorded
- [ ] ISO SHA256 matches the release page
- [ ] USB stick written and ejected
- [ ] Ethernet, wired keyboard and monitor connected

Next: [Phase 1: Install Omarchy](01-install-omarchy.md)
