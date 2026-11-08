# Spark GB10 Display/GUI Failure

## Symptom
- Spark ($SPARK_HOST, GB10 Grace Blackwell) plugged into monitor → blank screen
- GDM running (`systemctl status gdm` shows active) but no login screen visible
- `journalctl -u gdm` shows repeated failures:
  ```
  Gdm: GdmDisplay: Session never registered, failing
  Gdm: on_display_added: assertion 'GDM_IS_REMOTE_DISPLAY (display)' failed
  GdmLocalDisplayFactory: maximum number of X display failures reached
  ```

## Root Cause
NVIDIA display driver failing to initialize X/Wayland on GB10 hardware.
- Kernel 6.17.0-1026-nvidia with NVIDIA driver detects `/dev/dri/card0`, `card1` (GPU hardware present)
- But the DRM/KMS + NVIDIA display path can't bind to the physical connector
- This is a known compatibility gap: GB10 is very new ARM+NVIDIA hardware, many distros lack proper driver support

## Diagnostic Steps
```bash
# 1. Check if GDM is in a failure loop
journalctl -u gdm --no-pager -n 40

# 2. Check display servers listening
ss -tlnp

# 3. Verify GPU is detected
ls /dev/dri/

# 4. Check kernel version
uname -r

# 5. Check session status
loginctl list-sessions
```

## Workarounds
1. **Headless-only mode** — skip the GUI entirely, use SSH + nohup/screen/tmux for everything
2. **Reboot** — sometimes the EDID/handshake recovers after a full power cycle
3. **Different cable/port** — try the other HDMI/DP port on the unit
4. **Alternative distro** — try one with better GB10 support (Ubuntu 24.04+ LTS with newer NVIDIA drivers)

## Note
This is a hardware/driver limitation, not a config error. The vLLM API on port 8000 runs fine in this state.
