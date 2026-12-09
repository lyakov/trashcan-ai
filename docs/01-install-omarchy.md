# Phase 1: Install Omarchy

**Goal:** Replace macOS with Omarchy, with full-disk encryption on.
**Time:** 30 to 45 minutes.
**Point of no return:** Yes. The installer erases the whole SSD, including macOS.

---

## 1.1 What is different on this Mac

The Omarchy Mac guide starts with "disable Secure Boot in Startup Security Utility". **Skip that step.** Startup Security Utility only exists on Macs with an Apple T2 chip (2018 and later). The 2013 Mac Pro has no T2 chip and no Secure Boot setting, so it will boot a USB stick without any changes.

---

## 1.2 Boot the installer

1. Shut the Mac down completely.
2. Insert the Omarchy USB stick.
3. Press the power button, then immediately **press and hold Option** on the wired keyboard. On a PC keyboard (such as a Lenovo), Option is the **Alt** key and Cmd is the **Windows** key.
4. Let go when the boot picker appears.
5. Choose the orange **EFI Boot** icon.

**If you see no boot picker:** Try a different monitor port, or hold Option a little longer after the startup chime. If only the internal disk shows, re-write the USB stick (Phase 0.3).

---

## 1.3 Run the installer

The installer walks you through a short series of prompts. Expect to be asked for:

| Prompt | What to enter | Notes |
|---|---|---|
| Keyboard layout | Your layout | |
| Username and password | Your choice | This password is also your `sudo` password |
| Hostname | `trashcan` | The rest of this guide uses this name. Any name works if you substitute it |
| Time zone | America/New_York | |
| Target disk | The ~1 TB **APPLE SSD SM1024G** | Make sure you do not pick the USB stick |
| Disk encryption passphrase | A strong passphrase you will type at every boot | **Write it down somewhere safe.** If it is lost, the data cannot be recovered |
| Network | Ethernet should connect on its own; skip Wi-Fi | |

Confirm the erase when asked. The installer then copies the system and finishes on its own.

**Why encryption is mandatory:** Omarchy 4.6 encrypts every new install. You agreed to this; the only practical effect is that you type the passphrase each time you power on.

---

## 1.4 First boot

1. Remove the USB stick when told and let the Mac restart.
2. At the Omarchy boot splash, type the **disk encryption passphrase**.
3. Log in with your username and password.
4. Open a terminal with **Super + Enter** (Super is the Windows key on a PC keyboard, Cmd on an Apple keyboard).

Check the basics:

```bash
uname -r          # kernel version, expect 6.19 or newer (7.x likely)
ip -br addr       # an Ethernet interface should show UP with an IP address
ping -c 3 archlinux.org
```

**Why the kernel version matters:** Starting with Linux 6.19, the FirePro D700 (GCN 1.0, "Southern Islands") uses the modern `amdgpu` driver by default. That driver is what provides Vulkan, which is how llama.cpp uses the GPUs. Older kernels needed extra boot flags, which is why both inspiration sources (on Ubuntu) had them.

---

## 1.5 Update the system

Bring everything current before you test the hardware, so you test the versions you will actually run.

- Omarchy menu: **Super + Alt + Space** then **Update > Omarchy**, or
- In a terminal: `omarchy update`

Reboot after the update (`systemctl reboot`), enter the passphrase again and log back in.

**Why now:** Omarchy takes a snapshot before updates, so if an update causes a problem you can roll back (see Phase 8). Updating on a fresh install is the lowest-risk moment to do it.

---

## Exit criteria

- [ ] Omarchy desktop loads after entering the disk passphrase
- [ ] `uname -r` shows 6.19 or newer
- [ ] Ethernet has an IP address and internet works
- [ ] System updated and rebooted

Next: [Phase 2: Hardware validation](02-hardware-validation.md)
