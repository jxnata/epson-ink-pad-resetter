"""
Epson Printer Models Configuration

Each model has its OWN read key (rkey), write key (wkey) and set of EEPROM
addresses. These are NOT interchangeable between models — sending another
model's key makes the printer answer ||:42:NG; and nothing gets written.

`reset` values are not always zero: on most L-series the last platen address
must be written with 0x5E, not 0x00.

Data extracted from the Epson-Waste-Reset database (itself derived from the
reinkpy project). See README for credits.
"""

PRINTER_SPECS = {
    # --- L120 family -------------------------------------------------------
    "L120": {
        "rkey": 0x0392,
        "wkey": b"Svecfdjb",
        "mem_high": 0x1FF,
        "pads": [
            {"desc": "Main pad counter", "addr": [0x18, 0x19], "reset": [0x00, 0x00]},
            {"desc": "Platen pad counter", "addr": [0x1C, 0x1D, 0x2E], "reset": [0x00, 0x00, 0x5E]},
            {"desc": "Main pad counter (2)", "addr": [0x1E], "reset": [0x00]},
        ],
    },
}

# Most L-series share the same address layout; only the keys differ.
_CLASSIC_PADS = [
    {"desc": "Main pad counter", "addr": [0x18, 0x19], "reset": [0x00, 0x00]},
    {"desc": "Platen pad counter", "addr": [0x1C, 0x1D, 0x2E], "reset": [0x00, 0x00, 0x5E]},
    {"desc": "Main pad counter (2)", "addr": [0x1E], "reset": [0x00]},
]

_L3110_PADS = [
    {"desc": "Platen pad counter", "addr": [0x1C, 0x34, 0x35, 0x36, 0x37],
     "reset": [0x00, 0x00, 0x00, 0x5E, 0x5E]},
    {"desc": "Main pad counter", "addr": [0x2F, 0x30, 0x31, 0x32, 0x33],
     "reset": [0x00, 0x00, 0x00, 0x00, 0x00]},
]

_L3210_PADS = [
    {"desc": "Platen pad counter", "addr": [0x1C, 0x34, 0x35, 0x36, 0x37, 0xFF],
     "reset": [0x00, 0x00, 0x00, 0x5E, 0x5E, 0x5E]},
    {"desc": "Main pad counter", "addr": [0x2F, 0x30, 0x31, 0x32, 0x33, 0xFC, 0xFD, 0xFE],
     "reset": [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]},
]

# (model, rkey, wkey, mem_high, pads)
for _model, _rkey, _wkey, _mem_high, _pads in [
    ("L130", 0x0282, b"Hfscfsb+", 0x1FF, _CLASSIC_PADS),
    ("L210", 0x0941, b"Xblbupcj", 0x1FF, _CLASSIC_PADS),
    ("L220", 0x0282, b"Hfscfsb+", 0x1FF, _CLASSIC_PADS),
    ("L310", 0x0282, b"Hfscfsb+", 0x1FF, _CLASSIC_PADS),
    ("L350", 0x0941, b"Xblbupcj", 0x1FF, _CLASSIC_PADS),
    ("L355", 0x0941, b"Xblbupcj", 0x1FF, _CLASSIC_PADS),
    ("L360", 0x0282, b"Hfscfsb+", 0x1FF, _CLASSIC_PADS),
    ("L365", 0x0282, b"Hfscfsb+", 0x1FF, _CLASSIC_PADS),
    ("L375", 0x0144, b"Hfscfsb+", 0x1FF, _CLASSIC_PADS),
    ("L380", 0x0810, b"Tjobcvoh", 0x1FF, _CLASSIC_PADS),
    ("L385", 0x0810, b"Tjobcvoh", 0x1FF, _CLASSIC_PADS),
    ("L395", 0x0810, b"Tjobcvoh", 0x1FF, _CLASSIC_PADS),
    ("L405", 0x0395, b"Nbojokbv", 0x1FF, _CLASSIC_PADS),
    ("L455", 0x0169, b"Hb{bojb+", 0x1FF, _CLASSIC_PADS),
    ("L475", 0x0144, b"Hb{bojb+", 0x1FF, _CLASSIC_PADS),
    ("L495", 0x0810, b"Tjobcvoh", 0x1FF, _CLASSIC_PADS),
    ("L565", 0x0282, b"Hfscfsb+", 0x1FF, _CLASSIC_PADS),
    ("L575", 0x0144, b"Hfscfsb+", 0x7FF, _CLASSIC_PADS),
    ("L3110", 0x0797, b"Nbsjcbzb", 0x7FF, _L3110_PADS),
    ("L3150", 0x0797, b"Nbsjcbzb", 0x7FF, _L3110_PADS),
    ("L3160", 0x0797, b"Nbsjcbzb", 0x7FF, _L3110_PADS),
    ("L5190", 0x0797, b"Nbsjcbzb", 0x7FF, _L3110_PADS),
    ("L3210", 0x364A, b"Nbsjcbzb", 0x7FF, _L3210_PADS),
    ("L3250", 0x364A, b"Nbsjcbzb", 0x7FF, _L3210_PADS),
    ("L3260", 0x364A, b"Nbsjcbzb", 0x7FF, _L3210_PADS),
]:
    PRINTER_SPECS[_model] = {
        "rkey": _rkey,
        "wkey": _wkey,
        "mem_high": _mem_high,
        "pads": _pads,
    }

# L396 has extra counters despite looking like a classic L-series.
PRINTER_SPECS["L396"] = {
    "rkey": 0x0395,
    "wkey": b"Nbojokbv",
    "mem_high": 0x1FF,
    "pads": [
        {"desc": "Main pad counter", "addr": [0x18, 0x19, 0x1A, 0x1B],
         "reset": [0x00, 0x00, 0x00, 0x00]},
        {"desc": "Platen pad counter", "addr": [0x1C, 0x1D, 0x2E, 0x2F],
         "reset": [0x00, 0x00, 0x5E, 0x5E]},
        {"desc": "Main pad counter (2)", "addr": [0x1E, 0x22], "reset": [0x00, 0x00]},
    ],
}

PRINTER_SPECS["L1300"] = {
    "rkey": 0x0832,
    "wkey": b"LpubHfef",
    "mem_high": 0x1FF,
    "pads": [
        {"desc": "Platen pad counter", "addr": [0x24, 0x25, 0x5A], "reset": [0x00, 0x00, 0x5E]},
        {"desc": "Main pad counter", "addr": [0x26, 0x27, 0x58], "reset": [0x00, 0x00, 0x00]},
    ],
}


def find_spec(name):
    """Resolve a spec from a model name or a USB descriptor string.

    Accepts things like "L120", "EPSON L120 Series", "epson l3150".
    Returns (model_name, spec) or (None, None).
    """
    if not name:
        return None, None

    upper = str(name).upper()
    if upper in PRINTER_SPECS:
        return upper, PRINTER_SPECS[upper]

    # Longest match first, so "L3110" wins over "L310" in "EPSON L3110 Series".
    for model in sorted(PRINTER_SPECS, key=len, reverse=True):
        if model in upper:
            return model, PRINTER_SPECS[model]

    return None, None


# --- SNMP (Wi-Fi) path ------------------------------------------------------
# Same factory command as USB, only carried over an SNMP OID instead of D4.
# 65.190.160 = 0x41 0xBE 0xA0 (read), 66.189.33 = 0x42 0xBD 0x21 (write).
EEPROM_LINK = "1.3.6.1.4.1.1248.1.2.2.44.1.1.2.1"
READ_PREFIX = "124.124.7.0."
READ_MIDDLE = ".65.190.160."
WRITE_PREFIX = "124.124.16.0."
WRITE_MIDDLE = ".66.189.33."
