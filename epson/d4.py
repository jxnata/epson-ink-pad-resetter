"""
IEEE 1284.4 (D4) transport for Epson factory/NVRAM commands.

Epson printers do not expose EEPROM access through plain ESC/P. The waste ink
counters live behind a "factory command" that must travel inside an IEEE 1284.4
packet, on the EPSON-CTRL channel, with the D4 credit handshake honoured.

Wire format of a factory command payload:

    7C 7C <ilen LE16> <rkey LE16> <c> <~c> <ror1(c)> <addr LE16> [value] [wkey]

    c = 0x41 ('A') -> read   (ilen = 7)
    c = 0x42 ('B') -> write  (ilen = 16 with an 8-byte write key)

That payload is then wrapped in a D4 data packet on socket (0x02, 0x02).

Protocol derived from Epson-Waste-Reset (Apache-2.0), cross-checked against
reinkpy. See README for credits.
"""

import re
import struct
import time

import usb.core

# D4 sockets
SOCKET_CTRL = 0x02          # EPSON-CTRL

# Factory command opcodes
CMD_READ = 0x41             # 'A'
CMD_WRITE = 0x42            # 'B'

# Fixed opening sequence. The three leading NULs flush the parser state.
CMD_ENTER_D4 = b"\x00\x00\x00\x1b\x01@EJL 1284.4\n@EJL\n@EJL\n"
CMD_ENTER_D4_REPLY = b"\x00\x00\x00\x08\x01\x00\xc5\x00"
CMD_INIT = b"\x00\x00\x00\x08\x01\x00\x00\x10"
CMD_OPEN_CHANNEL = b"\x00\x00\x00\x11\x01\x00\x01\x02\x02\x01\x00\x01\x00\x00\x00\x00\x00"
CMD_CREDIT = b"\x00\x00\x00\x0b\x01\x00\x03\x02\x02\x00\x01"
CMD_CREDIT_REQUEST = b"\x00\x00\x00\x0d\x01\x00\x04\x02\x02\xff\xff\x00\x01"

_EE_RE = re.compile(rb"EE:([0-9A-Fa-f]{6});")


class D4Error(Exception):
    pass


class WriteRejected(D4Error):
    """Printer answered ||:42:NG; — the write key does not match this model."""


def hexdump(data, prefix=""):
    out = []
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        hexpart = " ".join(f"{b:02x}" for b in chunk).ljust(47)
        text = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        out.append(f"{prefix}{off:04x}  {hexpart}  |{text}|")
    return "\n".join(out) if out else f"{prefix}(empty)"


class D4Link:
    """A D4 session over a pair of USB bulk endpoints."""

    def __init__(self, ep_out, ep_in, verbose=False, log=None):
        self.ep_out = ep_out
        self.ep_in = ep_in
        self.verbose = verbose
        self.log = log or (lambda msg: None)
        self._open = False

    # ---------------------------------------------------------------- framing

    @staticmethod
    def pack(payload, psid=0, ssid=0, credit=1, control=0):
        """D4 header: psid, ssid, length (big-endian), credit, control."""
        return struct.pack(">BBHBB", psid, ssid, 6 + len(payload), credit, control) + payload

    @staticmethod
    def factory_command(rkey, opcode, body):
        """|| <ilen LE16> <rkey LE16> <c> <~c> <ror1(c)> <body>"""
        inner = struct.pack(
            "<HBBB",
            rkey,
            opcode,
            ~opcode & 0xFF,
            ((opcode >> 1) & 0x7F) | ((opcode << 7) & 0x80),
        ) + body
        return b"||" + struct.pack("<H", len(inner)) + inner

    # ------------------------------------------------------------------- i/o

    def _write(self, data):
        if self.verbose:
            self.log(f"[OUT] {len(data)} bytes\n{hexdump(data, '  ')}")
        written = self.ep_out.write(data, timeout=2000)
        if written != len(data):
            raise D4Error(f"Incomplete USB write: {written}/{len(data)} bytes")

    def drain(self, timeout=250):
        """Read the IN endpoint until it goes quiet."""
        data = b""
        while True:
            try:
                chunk = self.ep_in.read(self.ep_in.wMaxPacketSize or 512, timeout=timeout)
            except usb.core.USBError:
                break
            if not len(chunk):
                break
            data += bytes(chunk)
        if self.verbose:
            self.log(f"[IN ] {len(data)} bytes\n{hexdump(data, '  ')}")
        return data

    def _send_ctrl(self, payload):
        """Send one factory command on the CTRL channel and return the reply."""
        # Replenish credit before every data packet, exactly as the printer expects.
        self._write(CMD_CREDIT)
        self.drain()
        self._write(CMD_CREDIT_REQUEST)
        self.drain()
        # NOTE: credit must be 0 on data packets — a non-zero value wedges the
        # printer's buffer and every later packet is silently dropped.
        self._write(self.pack(payload, psid=SOCKET_CTRL, ssid=SOCKET_CTRL, credit=0))
        return self.drain()

    # --------------------------------------------------------------- session

    def open(self):
        if self._open:
            return
        self._write(CMD_ENTER_D4)
        reply = self.drain(timeout=500)
        if CMD_ENTER_D4_REPLY not in reply:
            # Not fatal on every model, but worth surfacing when debugging.
            self.log(f"[!] Unexpected reply when entering D4 mode: {reply.hex() or '(empty)'}")
        self._write(CMD_INIT)
        self.drain()
        self._write(CMD_OPEN_CHANNEL)
        self.drain()
        self._open = True

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *exc):
        self._open = False
        return False

    # --------------------------------------------------------------- EEPROM

    def read_eeprom(self, rkey, addr):
        """Read one EEPROM byte. Returns None if the reply is unusable."""
        payload = self.factory_command(rkey, CMD_READ, struct.pack("<H", addr))
        reply = self._send_ctrl(payload)
        match = _EE_RE.search(reply)
        if not match:
            return None
        raw = bytes.fromhex(match.group(1).decode("ascii"))
        # Reply echoes the address big-endian, then the value.
        echoed, value = struct.unpack(">HB", raw)
        if echoed != addr:
            self.log(f"[!] Address mismatch in reply: asked for {addr:#06x}, got {echoed:#06x}")
            return None
        return value

    def write_eeprom(self, rkey, addr, value, wkey):
        """Write one EEPROM byte. Returns True only on an explicit ||:42:OK;."""
        payload = self.factory_command(
            rkey, CMD_WRITE, struct.pack("<HB", addr, value) + wkey
        )
        reply = self._send_ctrl(payload)
        if b":42:NG;" in reply:
            raise WriteRejected(
                f"Printer rejected the write at {addr:#06x} (||:42:NG;). "
                f"Write key '{wkey.decode('ascii', 'replace')}' is not valid for this model."
            )
        return b":42:OK;" in reply

    def write_and_verify(self, rkey, addr, value, wkey, retries=2):
        """Write, then read the address back to confirm it actually took."""
        for attempt in range(1, retries + 1):
            acked = self.write_eeprom(rkey, addr, value, wkey)
            readback = self.read_eeprom(rkey, addr)
            if acked and readback == value:
                return True, readback
            if attempt < retries:
                time.sleep(0.2)
        return False, readback
