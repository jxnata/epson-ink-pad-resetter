#!/usr/bin/env python3
"""
Epson Ink Pad Resetter - Web Application
Simple browser GUI to reset Epson waste ink counters
"""

from flask import Flask, render_template, request, jsonify
import re
from struct import pack, unpack
import os
import sys

try:
    from easysnmp import Session
except ImportError:
    Session = None

try:
    from epson.usb_printer import EpsonUSBPrinter, list_epson_usb_printers
    USB_AVAILABLE = True
except ImportError:
    USB_AVAILABLE = False

app = Flask(__name__)

# Single source of truth for keys/addresses — see epson/models.py.
from epson.models import (
    EEPROM_LINK,
    READ_PREFIX,
    READ_MIDDLE,
    WRITE_PREFIX,
    WRITE_MIDDLE,
    PRINTER_SPECS,
    find_spec,
)

class EpsonPrinter:
    """Wi-Fi (SNMP) path. Carries the same factory command as the USB path,
    only wrapped in an SNMP OID instead of an IEEE 1284.4 packet."""

    def __init__(self, ip, snmp_community="public"):
        self.ip = ip
        self.snmp_community = snmp_community
        self.session = None
        self.model = None
        self.spec = None
        self.model_string = "Unknown"

    def connect(self):
        try:
            self.session = Session(
                hostname=self.ip,
                community=self.snmp_community,
                version=1,
                timeout=5
            )
            self.session.get("1.3.6.1.2.1.1.5.0")
            self.get_model()
            if self.spec is None:
                return False, (
                    f"Model '{self.model_string}' is not in the key table. "
                    f"Known models: {', '.join(sorted(PRINTER_SPECS))}"
                )
            return True, f"Connected: {self.model}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    def get_model(self):
        try:
            self.model_string = self.session.get("1.3.6.1.2.1.1.5.0").value
        except Exception:
            self.model_string = "Unknown"
        self.model, self.spec = find_spec(self.model_string)
        return self.model_string

    def read_eeprom_addr(self, addr):
        if not self.session:
            raise Exception("Not connected")

        addr_hi, addr_lo = unpack("BB", pack(">H", addr))
        rkey_hi, rkey_lo = unpack("BB", pack(">H", self.spec["rkey"]))
        oid = (f"{EEPROM_LINK}.{READ_PREFIX}{rkey_lo}.{rkey_hi}"
               f"{READ_MIDDLE}{addr_lo}.{addr_hi}")

        response = self.session.get(oid).value
        match = re.search(r"EE:([0-9A-Fa-f]{6});", response)
        if not match:
            raise ValueError(f"Invalid reply reading {addr:#06x}: {response}")
        return int(match.group(1)[4:6], 16)

    def write_eeprom(self, addr, value):
        if not self.session:
            raise Exception("Not connected")

        addr_hi, addr_lo = unpack("BB", pack(">H", addr))
        rkey_hi, rkey_lo = unpack("BB", pack(">H", self.spec["rkey"]))
        wkey = ".".join(str(b) for b in self.spec["wkey"])
        oid = (f"{EEPROM_LINK}.{WRITE_PREFIX}{rkey_lo}.{rkey_hi}"
               f"{WRITE_MIDDLE}{addr_lo}.{addr_hi}.{value}.{wkey}")

        self.session.get(oid)

    def read_waste_counter(self):
        results = []
        for pad in self.spec["pads"]:
            values = []
            for addr in pad["addr"]:
                try:
                    values.append((addr, self.read_eeprom_addr(addr)))
                except Exception:
                    values.append((addr, None))
            results.append({"desc": pad["desc"], "values": values})
        return results

    def reset_waste_counter(self):
        for pad in self.spec["pads"]:
            for addr, value in zip(pad["addr"], pad["reset"]):
                self.write_eeprom(addr, value)
        return self.read_waste_counter()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/status', methods=['POST'])
def api_status():
    if Session is None:
        return jsonify({"success": False, "error": "Wi-Fi mode unavailable (easysnmp not installed). Use the USB tab."})
    try:
        data = request.json
        ip = data.get('ip')
        
        if not ip:
            return jsonify({"success": False, "error": "No IP address provided"})
        
        printer = EpsonPrinter(ip)
        success, message = printer.connect()
        
        if not success:
            return jsonify({"success": False, "error": message})
        
        return jsonify({
            "success": True,
            "model": printer.model,
            "pads": _serialize_pads(printer.read_waste_counter())
        })
    
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/reset', methods=['POST'])
def api_reset():
    if Session is None:
        return jsonify({"success": False, "error": "Wi-Fi mode unavailable (easysnmp not installed). Use the USB tab."})
    try:
        data = request.json
        ip = data.get('ip')
        
        if not ip:
            return jsonify({"success": False, "error": "No IP address provided"})
        
        printer = EpsonPrinter(ip)
        success, message = printer.connect()
        
        if not success:
            return jsonify({"success": False, "error": message})
        
        return jsonify({
            "success": True,
            "model": printer.model,
            "pads": _serialize_pads(printer.reset_waste_counter()),
            "message": ("Reset complete. Power the printer off and on with its "
                        "physical button to commit the EEPROM.")
        })
    
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/usb/list', methods=['GET'])
def api_usb_list():
    if not USB_AVAILABLE:
        return jsonify({"success": False, "error": "pyusb not installed. Run: pip install pyusb"})
    try:
        devices = list_epson_usb_printers()
        return jsonify({"success": True, "printers": devices})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


def _serialize_pads(pads):
    return [
        {
            "desc": pad["desc"],
            "values": [{"addr": f"0x{a:02x}", "value": v} for a, v in pad["values"]],
        }
        for pad in pads
    ]


def _usb_connect(data):
    printer = EpsonUSBPrinter(product_id_hex=data.get('product_id'))
    ok, msg = printer.connect()
    if not ok:
        return None, msg

    spec = printer.spec
    if data.get('model'):
        _model, spec = find_spec(data['model'])
        if spec is None:
            printer.disconnect()
            return None, f"Model '{data['model']}' is not in the key table."
        printer.model = _model
    if spec is None:
        printer.disconnect()
        return None, (
            f"Could not recognise the model from the USB descriptor "
            f"('{printer.product_str}'). Pick the model manually."
        )
    printer.spec = spec
    return printer, msg


@app.route('/api/usb/status', methods=['POST'])
def api_usb_status():
    if not USB_AVAILABLE:
        return jsonify({"success": False, "error": "pyusb not installed. Run: pip install pyusb"})
    printer = None
    try:
        printer, msg = _usb_connect(request.json or {})
        if printer is None:
            return jsonify({"success": False, "error": msg})

        pads = printer.read_waste_counters()
        if all(v is None for pad in pads for _a, v in pad["values"]):
            return jsonify({"success": False, "error": (
                "No EEPROM address answered. Stop CUPS "
                "(cancel -a -x && sudo launchctl stop org.cups.cupsd) and run the app with sudo."
            )})

        return jsonify({"success": True, "model": printer.model, "pads": _serialize_pads(pads)})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})
    finally:
        if printer:
            printer.disconnect()


@app.route('/api/usb/reset', methods=['POST'])
def api_usb_reset():
    if not USB_AVAILABLE:
        return jsonify({"success": False, "error": "pyusb not installed. Run: pip install pyusb"})
    printer = None
    try:
        printer, msg = _usb_connect(request.json or {})
        if printer is None:
            return jsonify({"success": False, "error": msg})

        ok, written, total, details = printer.reset_waste_counters()
        payload = {
            "model": printer.model,
            "written": written,
            "total": total,
            "details": [
                {
                    "pad": d["pad"],
                    "addr": f"0x{d['addr']:02x}",
                    "expected": d["expected"],
                    "readback": d["readback"],
                    "ok": d["ok"],
                    "error": d["error"],
                }
                for d in details
            ],
        }

        if not ok:
            failure = next((d["error"] for d in details if d["error"]), None)
            payload["success"] = False
            payload["error"] = failure or (
                f"Incomplete reset: {written}/{total} addresses confirmed."
            )
            return jsonify(payload)

        payload["success"] = True
        payload["pads"] = _serialize_pads(printer.read_waste_counters())
        payload["message"] = (
            f"Reset complete on {printer.model}. "
            "Power the printer off and on with its physical button to commit the EEPROM."
        )
        return jsonify(payload)

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})
    finally:
        if printer:
            printer.disconnect()


if __name__ == '__main__':
    print("\n" + "="*60)
    print("🖨️  Epson Ink Pad Resetter - Web Interface")
    print("="*60)
    print("\n✅ Server running at: http://localhost:5000")
    print("\n🌐 Open your browser at: http://localhost:5000")
    print("\n💡 Ctrl+C to stop the server\n")
    print("="*60 + "\n")
    
    app.run(debug=True, host='127.0.0.1', port=5000)
