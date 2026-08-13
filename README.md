# 🖨️ Epson Ink Pad Resetter

[![License: GPL v3](https://img.shields.io/badge/license-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-green.svg)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg)](#-quick-start-usb)
[![Transport](https://img.shields.io/badge/transport-USB%20%28IEEE%201284.4%29%20%7C%20SNMP-orange.svg)](#-how-it-works)
[![Models](https://img.shields.io/badge/models-26%20L--series-brightgreen.svg)](#-supported-models)
[![Tested on](https://img.shields.io/badge/verified%20on-Epson%20L120-success.svg)](#-supported-models)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-ff69b4.svg)](CONTRIBUTING.md)

> **Topics:** `epson` · `waste-ink-counter` · `ink-pad-reset` · `printer` ·
> `reverse-engineering` · `ieee1284` · `usb` · `snmp` · `right-to-repair` · `python`

**Reset the waste ink pad counter on Epson printers** without paying for tools
like WICReset or running a sketchy `AdjProg.exe`. Free, open source, and it
tells you exactly what it wrote and whether the printer accepted it.

Works over **USB** (for printers with no network, like the L120) and over
**Wi-Fi/SNMP**.

---

## 🎯 The problem

Epson printers count how much ink ends up in the waste pad and hard-stop once
that counter hits a threshold — even when the printer is otherwise fine. The
official fix is a paid reset tool. You bought the printer; you get to repair it.

---

## ⚡ Quick start (USB)

```bash
brew install libusb                    # macOS; on Debian/Ubuntu: apt install libusb-1.0-0
pip install -r requirements.txt

python3 reset_l120.py --list           # list connected Epson printers
python3 reset_l120.py --dry-run        # read the counters only, write nothing
python3 reset_l120.py                  # read, reset, and verify by reading back
python3 reset_l120.py -v               # + hexdump of every USB packet
```

Then **power the printer off and on with its physical button** — the EEPROM is
only committed on a power cycle.

Example run on an L120:

```
Connected: L120

Model: L120   rkey=0x0392   wkey=Svecfdjb

Current counters:
  Main pad counter         0x18=0x3f  0x19=0x18
  Platen pad counter       0x1c=0x82  0x1d=0x29  0x2e=0x68
  Main pad counter (2)     0x1e=0x00

Writing reset values...
  0x18 <- 0x00  (read back: 0x00)  OK
  0x19 <- 0x00  (read back: 0x00)  OK
  0x1c <- 0x00  (read back: 0x00)  OK
  0x1d <- 0x00  (read back: 0x00)  OK
  0x2e <- 0x5e  (read back: 0x5e)  OK
  0x1e <- 0x00  (read back: 0x00)  OK

6/6 addresses written and verified.
```

> ⚠️ **There is no button combination that resets the waste pad counter.**
> The button trick that circulates online is the ink level reset (*ink charge*)
> and it does not touch this counter. The only way is writing to the EEPROM.

---

## 🌐 Web UI

```bash
python3 app.py
# open http://localhost:5000
```

Two tabs: **USB (cable)** and **Wi-Fi / Network**. The USB tab has a
**Read counters** button that only reads — use it first to confirm the protocol
works on your printer before writing anything.

The Wi-Fi tab needs `easysnmp`, which is optional and not installed by default:

```bash
pip install easysnmp        # requires net-snmp headers
```

---

## 🔬 How it works

Epson printers do not expose EEPROM access through plain ESC/P. The waste ink
counters sit behind a *factory command* that has to travel inside an
**IEEE 1284.4 (D4)** packet, on the `EPSON-CTRL` channel, with the D4 credit
handshake honoured. The payload looks like this:

```
||  <ilen LE16>  <rkey LE16>  <c>  <~c>  <ror1(c)>  <addr LE16>  [value]  [wkey]
7C 7C
```

* `c = 0x41 ('A')` → read → `41 BE A0`, `ilen = 7`
* `c = 0x42 ('B')` → write → `42 BD 21`, `ilen = 16` (with an 8-byte write key)

A successful write is confirmed by the printer replying `||:42:OK;`. A rejected
one replies `||:42:NG;`, which means the write key does not match the model.

The same factory command is used on both transports — over D4 for USB
(`epson/d4.py`) and wrapped in an SNMP OID for Wi-Fi (`app.py`).

Two details that will silently wedge the hardware if you get them wrong:

* the **credit byte on data packets must be `0x00`** — anything else jams the
  printer's buffer and every later packet is dropped;
* you must **drain the IN endpoint after every packet**, or the next reply comes
  back misaligned.

---

## 📊 Supported models

Every model has its **own** read key (`rkey`), write key (`wkey`) and EEPROM
addresses — see `epson/models.py`. Keys are **not** interchangeable between
models: with the wrong key the printer answers `||:42:NG;` and nothing is
written. There is no "default config" that works.

| Model | Status | Notes |
|-------|--------|-------|
| **L120** | ✅ Tested over USB | `rkey=0x0392`, reset verified by read-back |
| L130 / L220 / L310 / L360 / L365 / L565 | ✅ Config | same address layout |
| L210 / L350 / L355 | ✅ Config | |
| L375 / L380 / L385 / L395 / L396 / L405 | ✅ Config | |
| L455 / L475 / L495 / L575 / L1300 | ✅ Config | |
| L3110 / L3150 / L3160 / L5190 | ✅ Config | different address layout |
| L3210 / L3250 / L3260 | ✅ Config | different address layout |

"Config" means the keys and addresses are in the table but the model has not
been verified against real hardware.

---

## ➕ Adding a model

Grab the `rkey`, `wkey` and pad addresses for your model from the
[Epson-Waste-Reset database](https://github.com/RxNaison/Epson-Waste-Reset/blob/main/database.json)
or [reinkpy's `epson.toml`](https://codeberg.org/atufi/reinkpy/src/branch/main/reinkpy/epson.toml),
then add an entry to `PRINTER_SPECS` in `epson/models.py`:

```python
"L3150": {
    "rkey": 0x0797,
    "wkey": b"Nbsjcbzb",
    "mem_high": 0x7FF,
    "pads": [
        {"desc": "Platen pad counter", "addr": [0x1C, 0x34, 0x35, 0x36, 0x37],
         "reset": [0x00, 0x00, 0x00, 0x5E, 0x5E]},
        {"desc": "Main pad counter", "addr": [0x2F, 0x30, 0x31, 0x32, 0x33],
         "reset": [0x00, 0x00, 0x00, 0x00, 0x00]},
    ],
},
```

Note that `reset` values are **not** always zero — on most L-series the last
platen address must be written with `0x5E`.

Verify with `--dry-run` first: if the reads come back with plausible values, the
keys are right. Then open a PR.

---

## 🧯 Troubleshooting

| Symptom | Cause and fix |
|---------|---------------|
| `Resource busy` / `Access denied` | CUPS is holding the USB interface. `cancel -a -x && sudo launchctl stop org.cups.cupsd` (restore with `start` afterwards). On Linux, run with `sudo`. |
| No address answers on `--dry-run` | The D4 handshake did not complete, or the `rkey` is wrong. Run with `-v` and inspect the packets. |
| `||:42:NG;` | The write key is not valid for this model. Try `--wkey <other>`. |
| No Epson device listed | libusb is missing (`brew install libusb`) or the printer is off. |

---

## ⚠️ About the pad itself

Resetting the counter only removes the software lock. **The pad is still
soaked.** If it is genuinely saturated, ink will leak out of the base of the
printer. Fine for an urgent print job — but plan on replacing or washing the pad,
or fitting an external waste tank.

---

## 🙏 Credits

This is a fork of [jmbento/epson-ink-pad-resetter](https://github.com/jmbento/epson-ink-pad-resetter),
originally by **jmbento**, rewritten around the real D4 protocol.

The protocol and the key/address database come from two reverse-engineering
projects:

* **[Epson-Waste-Reset](https://github.com/RxNaison/Epson-Waste-Reset)** (Apache-2.0)
  — the IEEE 1284.4 state machine and the model database. `epson/d4.py` is
  derived from this work.
* **[reinkpy](https://codeberg.org/atufi/reinkpy)** (AGPL-3.0) — used only as a
  reference to cross-check values; no code was copied.

---

## 📄 License

GPL v3 — see [LICENSE](LICENSE).
