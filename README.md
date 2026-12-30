# Axioo HYPE-R3 OLED HDMI on Ubuntu

The built-in HDMI port on one Axioo HYPE-R3 OLED worked in Windows but showed **No signal** in Ubuntu. A model-specific Intel display configuration override restored automatic monitor detection and video on the built-in HDMI port. The workaround loads a copy of the laptop's Video BIOS Table (VBT) into the Linux driver at boot. It does not flash or change the BIOS.

## Tested setup

| Item | Observed configuration |
|---|---|
| Laptop | Axioo HYPE-R3 OLED, board HYPE-R3 OLED revision 1.0 |
| BIOS | DN25CRV305 |
| Processor | Intel Core i3-1215U |
| Memory and storage | 22 GiB usable RAM reported by Ubuntu, VENTUZ NVMe SSD 512 GB (476.9 GiB reported) |
| Built-in display | 1920×1200 at approximately 60 Hz |
| Graphics | Intel Alder Lake-UP3 GT1 UHD Graphics, PCI ID `8086:46b3`, subsystem `1e50:8027`, revision `0c` |
| Ubuntu | 26.04.1 LTS, GNOME Shell 50.1 on Wayland, Intel `i915` |
| Kernels | Stock HDMI failed on `7.0.0-48-generic` and `7.0.0-56-generic`. Fix tested on `7.0.0-56-generic`. |
| Secure Boot | Enabled when tested |
| External monitors | MSI PRO MP243X, identified as MSI MP243X (1920×1080 at 60 and 100 Hz), and BenQ VW2245Z (1920×1080 at 60 Hz). |
| Comparison | Same monitor and HDMI cable via built-in HDMI and via USB-C to HDMI. Adapter make and Windows version were not recorded. |

## Test results

| Test | Result |
|---|---|
| Windows, direct HDMI | Picture worked, as reported by the laptop owner. |
| Ubuntu stock, direct HDMI | Monitor reacted audibly to cable insertion but showed No signal. HDMI connectors stayed disconnected and reported zero EDID bytes. |
| Ubuntu stock, manual connector reprobe | All three exposed HDMI connectors remained disconnected. |
| Ubuntu stock, USB-C to HDMI | Kernel hotplug event, DP-2 connected, 256-byte EDID, working picture at 1920×1080 at 60 Hz. |
| First override, move TC3 off the conflicting DDC pin | TC3 registered as HDMI-A-4 and received hotplug events. Reading the monitor over DDC failed with timeouts in both the normal and fallback paths. |
| First override plus MSI EDID and forced 1080p60 | Built-in HDMI produced a picture. This tested the video path with one known display profile. |
| Final override, native DDC and automatic detection | TC3 registered as HDMI-A-3 and read 256 bytes of EDID from the MSI monitor. GNOME selected 1920×1080 at 60 Hz. The log shows connection, disconnection and reconnection. No EDID override or forced mode was used. |
| Persistent override, BenQ VW2245Z, direct HDMI | Detected automatically as HDMI-A-3. The driver read a 128-byte EDID. Active mode 1920×1080 at 60.000 Hz. |
| Persistent override, MSI MP243X, direct HDMI | Detected automatically as HDMI-A-3. The driver read a 256-byte EDID. The selected 100 Hz mode was active at 1920×1080 at 99.999 Hz. The owner reported a stable picture during the test. |

The final override has been verified with two external monitors. USB-C-to-HDMI with the final override, projectors, other BIOS versions, hardware revisions, and future kernels are unverified. The final override preserves DisplayPort in the TC2 VBT entry, but removes its HDMI/DVI declaration. Test any adapter you depend on.

## Generate the workaround

1. Boot Ubuntu normally without an existing `i915.vbt_firmware=` parameter. An active override can change the contents of the debugfs VBT dump.
2. Verify the model, board and BIOS, then identify the DRM card for Intel graphics:

   ```bash
   cat /sys/class/dmi/id/{sys_vendor,product_name,board_version,bios_version}
   lspci -nnk | sed -n '/VGA compatible controller/,+3p'
   for card in /sys/class/drm/card[0-9]*; do
     [ -e "$card/device" ] && printf '%s %s\n' "$card" "$(readlink -f "$card/device")"
   done
   ```

3. In this repository, copy the factory VBT. The tested machine used `card1` at PCI `0000:00:02.0`. If yours is numbered differently, substitute that number for `1`.

   ```bash
   sudo cat /sys/kernel/debug/dri/1/i915_vbt > factory-vbt.bin &&
     python3 tools/patch_vbt.py factory-vbt.bin
   ```

   Requires Python 3. The script only accepts the exact factory VBT captured on the tested machine. It verifies the generated file and refuses to overwrite an existing output. If the hash differs, keep your current configuration. Matching model names alone are insufficient.

4. Install the generated file under its model- and BIOS-specific name:

   ```bash
   sudo install -m 0644 axioo-hype-r3-oled-dn25crv305-i915-hdmi-native-ddc.vbt /usr/lib/firmware/
   ```

## Try it for one boot

Connect the display directly to built-in HDMI. At the GRUB menu, highlight Ubuntu, press **e** once to open the editor, and append this to the line beginning with `linux`. Leave the `initrd` line as it is. Press **Ctrl+X** or **F10** to boot.

```text
i915.vbt_firmware=axioo-hype-r3-oled-dn25crv305-i915-hdmi-native-ddc.vbt drm.debug=0x106 log_buf_len=8M
```

For a clean test, remove any prior `i915.vbt_firmware=`, `drm.edid_firmware=`, or forced HDMI `video=` option from that one-time GRUB edit. The setting expires on the next reboot.

```bash
cat /proc/cmdline
journalctl -kb | grep -E 'Found valid VBT firmware|TC3.*Using DDC|status updated.*connected'
for port in /sys/class/drm/card*-HDMI-A-*; do
  printf '%s %s EDID=' "${port##*/}" "$(cat "$port/status")"
  wc -c < "$port/edid"
done
```

Look for the model-specific file being loaded, a connected HDMI output, and a nonzero EDID length. Connector numbering can change. Confirm the display name and available modes under **Settings → Displays**. Before relying on it for presentations, verify HDMI hotplug, the USB-C adapter, and at least one representative projector with its native modes.

## Make it persistent after testing

On Ubuntu systems that use GRUB and support `/etc/default/grub.d`, add a dedicated drop-in. Remove any earlier VBT override from your existing GRUB configuration first. Keep just one `i915.vbt_firmware=` argument. Do not add the temporary debug, EDID or forced resolution options.

```bash
sudo tee /etc/default/grub.d/99-axioo-hype-r3-oled-dn25crv305-i915-hdmi.cfg >/dev/null <<'GRUB'
GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT i915.vbt_firmware=axioo-hype-r3-oled-dn25crv305-i915-hdmi-native-ddc.vbt"
GRUB
sudo update-grub
```

Reboot normally and repeat the verification. Firmware lookup worked from `/usr/lib/firmware` on the tested Ubuntu installation because `i915` loaded after the system switched to the installed root filesystem. An installation that loads `i915` earlier may also need to include the file in its initramfs. An error `-2` means the requested file was not found. Check both the exact filename in `/proc/cmdline` and where the driver can read it during boot.

## Roll back

If the one-time test affects the display, reboot without the manual GRUB option. If installed persistently, use GRUB's **e** editor to remove the `i915.vbt_firmware=` argument for that boot, then remove the drop-in:

```bash
sudo rm /etc/default/grub.d/99-axioo-hype-r3-oled-dn25crv305-i915-hdmi.cfg
sudo update-grub
```

After removing the boot parameter, the copied VBT file in `/usr/lib/firmware` is unused and can also be removed.

## Technical explanation

- The stock VBT maps DVO port DP-G to TC2 and DP-H to TC3 on this display engine. Pin 11 in the hotplug log refers to the driver's TC3 hotplug input. DDC pin numbering is a separate namespace.
- At boot `i915` tried to add HDMI on TC3, then reported that DDC pin 10 was already claimed by TC2. TC3 had an encoder but no HDMI connector exposed to userspace.
- Moving TC3 to DDC pin 11 let it register a connector but did not let the driver read EDID on this board. A saved MSI EDID proved the port could transmit video.
- The final override changes the DP-G child device type from `0x60d6` to `0x68c6`, retaining DisplayPort and clearing the HDMI/TMDS claim. It updates the VBT checksum byte and leaves the DP-H entry byte-for-byte unchanged. TC3 can then use its factory DDC assignment, resolved by `i915` as pin 10.
- The generator produces a byte-for-byte match to the VBT used in the successful test. Original and patched firmware binaries are excluded. Each user generates the override from their own machine's data.

### Evidence and source

- [Stock hotplug comparison](evidence/hdmi-hotplug-log.txt)
- [Stock boot conflict](evidence/hdmi-tc3-boot-log.txt)
- [Successful native DDC boot and hotplug](evidence/native-ddc-success.txt). The log uses the short filename from the experiment.
- [Persistent override verification with BenQ and MSI](evidence/persistent-override-monitors.txt)
- [Linux 7.0 Intel VBT mapping](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_bios.c)
- [Linux 7.0 Intel HDMI initialization](https://github.com/torvalds/linux/blob/v7.0/drivers/gpu/drm/i915/display/intel_hdmi.c)
