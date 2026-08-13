# 🤝 Contributing

Thanks for wanting to help. The most useful contribution by far is **confirming
a model works** — or adding one that doesn't.

## 🐛 Reporting bugs

1. Check whether it's already reported in [Issues](https://github.com/jxnata/epson-ink-pad-resetter/issues)
2. If not, open one with:
   - **Printer model** (exact, e.g. `L3150`)
   - **Operating system**
   - **Python version** (`python3 --version`)
   - **Full output of `python3 reset_l120.py --dry-run -v`** — the packet
     hexdump is what makes a protocol bug diagnosable
   - What you expected vs. what happened

Redact your printer's serial number if it appears in the dump.

## 📝 Adding support for a new model

Every model has its own read key (`rkey`), write key (`wkey`) and EEPROM
addresses. They are not interchangeable — with the wrong key the printer replies
`||:42:NG;` and nothing is written.

### 1. Find the parameters

Look your model up in the
[Epson-Waste-Reset database](https://github.com/RxNaison/Epson-Waste-Reset/blob/main/database.json)
or [reinkpy's `epson.toml`](https://codeberg.org/atufi/reinkpy/src/branch/main/reinkpy/epson.toml).

### 2. Add it to `epson/models.py`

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

Watch out: `reset` values are not always zero.

### 3. Verify with a read first

```bash
python3 reset_l120.py --model L3150 --dry-run
```

If plausible values come back, the keys are right — reads and writes travel the
exact same path, so a working read proves the protocol. Then run the reset and
confirm you get `n/n addresses written and verified`.

### 4. Open a PR

Include the `--dry-run` output before and the reset output after, and update the
model table in the README.

### If your model isn't in either database

It needs to be captured from a working reset tool. See the
[Epson-Waste-Reset replay guide](https://github.com/RxNaison/Epson-Waste-Reset#-contributing-a-new-printer-model-replay-fallback)
— capture the USB traffic in Wireshark inside a VM, then contribute the dump
upstream so everyone benefits.

## 🔀 Pull requests

1. Fork and branch: `git checkout -b feat/l3300-support`
2. Follow [PEP 8](https://www.python.org/dev/peps/pep-0008/)
3. Match the surrounding code style — comments explain *why*, not *what*
4. Describe **what** changed and **why**, and reference issues (`Fixes #123`)

### Checklist

- [ ] No hardcoded IPs or serial numbers
- [ ] Docstrings on new public functions
- [ ] README model table updated if you added a model
- [ ] Tested against real hardware, with output pasted into the PR

## 📚 Project structure

```
epson-ink-pad-resetter/
├── README.md
├── QUICK_START.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE                 # GPL v3
├── requirements.txt
├── app.py                  # Flask web UI + SNMP (Wi-Fi) path
├── reset_l120.py           # standalone USB CLI
├── epson/
│   ├── __init__.py
│   ├── d4.py               # IEEE 1284.4 transport + EEPROM read/write
│   ├── models.py           # per-model keys and addresses
│   └── usb_printer.py      # USB discovery and session handling
└── templates/
    └── index.html          # web UI
```

## 💬 Questions

Open a [Discussion](https://github.com/jxnata/epson-ink-pad-resetter/discussions)
rather than an issue.
