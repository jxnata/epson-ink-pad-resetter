# Changelog

All notable changes to this project are documented in this file.

## [2.0.0] - 2026-08-13

Rewritten around the real Epson factory-command protocol. The previous USB path
never worked on any model.

### Added
- `epson/d4.py` — IEEE 1284.4 (D4) transport: EJL handshake, `Init`,
  `OpenChannel` on the `EPSON-CTRL` socket, and the credit handshake
- EEPROM read support, so counters can be inspected before and after a reset
- Write verification: every address is read back and compared after writing
- `reset_l120.py` — standalone CLI with `--list`, `--dry-run`, `--model`,
  `--wkey` and `-v` (per-packet hexdump)
- `/api/usb/status` endpoint and a read-only "Read counters" button in the web UI
- Per-model specs for 26 L-series printers

### Fixed
- **USB transport was fabricated.** The old code sent `1B 69 65 <password> …`
  straight to the bulk endpoint. That command does not exist; EEPROM access
  requires IEEE 1284.4 framing.
- **Keys were wrong for most models.** A single `password = [74, 54]` and write
  key `Nbsjcbzb` were used for every printer. Those belong to the L3110/L3150
  family. The L120 uses `rkey = 0x0392` and `Svecfdjb`.
- **Addresses were wrong.** The old waste counter addresses (`48,49 / 50,51 /
  252,253`) do not correspond to the L-series layout. The L120 uses
  `0x18,0x19 / 0x1C,0x1D,0x2E / 0x1E`, and `0x2E` is written with `0x5E`, not
  zeroed.
- **macOS USB session was torn down before use.** `device.reset()` and an
  unconditional `set_configuration()` were dropping an already-configured
  device. Interface selection now prefers the printer-class interface instead of
  blindly taking `cfg[(0,0)]`.
- `is_kernel_driver_active()` no longer crashes on the macOS libusb backend.
- The SNMP write OID had a stray extra byte between the value and the write key.

### Removed
- The button-reset instructions in the web UI. No button combination resets the
  waste pad counter; that trick is the ink charge / ink level reset.
- Fabricated counter percentages, which were computed against invented limits.
- Documentation for `epson_resetter.py`, `epson_resetter_pro.py`, `printers.json`
  and the multi-printer/cron workflows — none of those files exist in this
  repository.

### Verified
- Epson L120 (PID `04b8:005e`), macOS: 6/6 addresses written and confirmed by
  read-back. All other models are configured but untested on hardware.

## [1.0.0] - 2026-03-11

- Initial release by [jmbento](https://github.com/jmbento): SNMP-based reset and
  a Flask web UI.
