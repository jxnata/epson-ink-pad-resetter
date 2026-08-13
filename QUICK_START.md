# ⚡ Quick Start

Your Epson printer is showing **"Ink Pad Full" / "Service Required"** and refuses
to print? This gets you printing again.

---

## Over USB (any Epson, including network-less models like the L120)

### 1. Clone and install

```bash
git clone https://github.com/jxnata/epson-ink-pad-resetter.git
cd epson-ink-pad-resetter
pip3 install -r requirements.txt
```

### 2. Install libusb

```bash
# macOS
brew install libusb

# Debian / Ubuntu
sudo apt install libusb-1.0-0
```

If you don't have Homebrew on macOS:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### 3. Find your printer

```bash
python3 reset_l120.py --list
```

```
Epson printers found:
  [OK ] 04b8:005e  L120  (EPSON L120 Series)
```

`[OK ]` means the model is in the key table. `[?  ]` means you'll need to pass
`--model` yourself.

### 4. Read the counters first

This only reads — nothing is written. If it returns plausible values, the
protocol is working on your printer and the reset will work too.

```bash
python3 reset_l120.py --dry-run
```

```
Current counters:
  Main pad counter         0x18=0x3f  0x19=0x18
  Platen pad counter       0x1c=0x82  0x1d=0x29  0x2e=0x68
  Main pad counter (2)     0x1e=0x00
```

### 5. Reset

```bash
python3 reset_l120.py
```

Every address is written and then **read back to verify**. You should see
`6/6 addresses written and verified.`

### 6. Power cycle

**Turn the printer off and on with its physical power button.** The EEPROM is
only committed on a power cycle. Then print a test page.

---

## Over Wi-Fi (SNMP)

Only for printers with a network connection.

```bash
pip3 install easysnmp     # optional dependency, needs net-snmp headers
python3 app.py
# open http://localhost:5000 and use the "Wi-Fi / Network" tab
```

Find the printer's IP on its panel: **Menu → Setup → Network → Status**, or:

```bash
ping epson.local
arp -a | grep -i epson
```

---

## ❌ Common problems

### `command not found: python`
Use `python3` instead.

### `No Epson USB printer found`
libusb isn't installed, or the printer is off. Check with `brew install libusb`
and confirm the printer appears in **System Information → USB**.

### `Resource busy` or `Access denied`
CUPS is holding the USB interface exclusively — likely because a print job is
stuck in the queue:

```bash
cancel -a -x
sudo launchctl stop org.cups.cupsd
# ...run the reset...
sudo launchctl start org.cups.cupsd
```

On Linux, run the script with `sudo`.

### No address answers on `--dry-run`
The D4 handshake didn't complete, or the read key is wrong for your model.
Run with `-v` to see the raw packets.

### `||:42:NG;`
The printer explicitly rejected the write: the write key isn't valid for this
model. Check the entry for your model in `epson/models.py`.

### Model not recognised
Pass it manually:

```bash
python3 reset_l120.py --model L3150
```

If your model isn't in `PRINTER_SPECS` at all, see "Adding a model" in the
[README](README.md).

---

## ⚠️ One thing to know

Resetting the counter removes the software lock but **does not empty the pad**.
If it's saturated, ink will leak from the base of the printer. Plan on replacing
or washing the pad.

---

Still stuck? [Open an issue](https://github.com/jxnata/epson-ink-pad-resetter/issues)
with your printer model, the full output, and your Python version.
