#!/usr/bin/env python3
"""
Waste ink pad counter reset for the Epson L120 and other L-series, over USB.

Usage:
    python3 reset_l120.py --list       # list connected Epson printers
    python3 reset_l120.py --dry-run    # read the counters only, write nothing
    python3 reset_l120.py              # read, reset and verify
    python3 reset_l120.py --model L120 --wkey Svecfdjb -v

Requires libusb (brew install libusb). On macOS it usually runs without sudo.
If you get "Resource busy" or "Access denied", CUPS is holding the interface:
    cancel -a -x && sudo launchctl stop org.cups.cupsd
    # ...run the reset...
    sudo launchctl start org.cups.cupsd
"""

import argparse
import sys

from epson.models import PRINTER_SPECS, find_spec
from epson.usb_printer import EpsonUSBPrinter, list_epson_usb_printers


def log(msg):
    print(msg, flush=True)


def print_counters(pads):
    for pad in pads:
        cells = []
        for addr, value in pad["values"]:
            cells.append(f"{addr:#04x}={'??' if value is None else f'{value:#04x}'}")
        log(f"  {pad['desc']:<24} {'  '.join(cells)}")


def cmd_list():
    printers = list_epson_usb_printers()
    if not printers:
        log("No Epson printer found on USB.")
        log("Check the cable, that the printer is on, and that libusb is installed (brew install libusb).")
        return 1
    log("Epson printers found:")
    for p in printers:
        mark = "OK " if p["supported"] else "?  "
        log(f"  [{mark}] 04b8:{p['product_id'][2:]}  {p['model']}  ({p['product_str'] or 'no descriptor'})")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Reset Epson waste ink pad counters over USB")
    parser.add_argument("--list", action="store_true", help="list connected Epson printers")
    parser.add_argument("--dry-run", action="store_true", help="read the counters only, write nothing")
    parser.add_argument("--model", help="force the model (e.g. L120) if the USB descriptor is not recognised")
    parser.add_argument("--wkey", help="force the write key (e.g. Svecfdjb)")
    parser.add_argument("--product-id", help="pick the device by PID (e.g. 0x005e)")
    parser.add_argument("-v", "--verbose", action="store_true", help="hexdump every USB packet")
    args = parser.parse_args()

    if args.list:
        return cmd_list()

    printer = EpsonUSBPrinter(product_id_hex=args.product_id, verbose=args.verbose, log=log)
    ok, msg = printer.connect()
    log(msg)
    if not ok:
        return 1

    try:
        spec = None
        if args.model:
            model, spec = find_spec(args.model)
            if spec is None:
                log(f"Model '{args.model}' is not in the table. Known: {', '.join(sorted(PRINTER_SPECS))}")
                return 1
            printer.model = model
        elif printer.spec is None:
            log(f"Could not recognise the model from the USB descriptor ('{printer.product_str}').")
            log("Run again with --model L120 (or the correct model).")
            return 1
        else:
            spec = printer.spec

        if args.wkey:
            spec = dict(spec, wkey=args.wkey.encode("ascii"))

        log(f"\nModel: {printer.model}   rkey={spec['rkey']:#06x}   wkey={spec['wkey'].decode('ascii')}")

        log("\nCurrent counters:")
        before = printer.read_waste_counters(spec)
        print_counters(before)

        if all(v is None for pad in before for _a, v in pad["values"]):
            log("\n[!] No address answered. Either the D4 handshake did not complete or the rkey is wrong.")
            log("    Run with -v to see the packets, and check that CUPS was stopped.")
            return 1

        if args.dry_run:
            log("\n--dry-run: nothing was written.")
            return 0

        log("\nWriting reset values...")
        ok, written, total, details = printer.reset_waste_counters(spec)
        for d in details:
            status = "OK" if d["ok"] else "FAILED"
            readback = "??" if d["readback"] is None else f"{d['readback']:#04x}"
            log(f"  {d['addr']:#04x} <- {d['expected']:#04x}  (read back: {readback})  {status}")
            if d["error"]:
                log(f"    {d['error']}")

        log(f"\n{written}/{total} addresses written and verified.")
        if not ok:
            log("\n[!] The reset did NOT complete. Nothing was committed — do not power off, try again with -v.")
            return 1

        log("\nCounters after the reset:")
        print_counters(printer.read_waste_counters(spec))

        log("\n" + "=" * 62)
        log("RESET COMPLETE.")
        log("Now power the printer OFF and ON with its physical button —")
        log("the EEPROM is only committed on a power cycle.")
        log("=" * 62)
        log("\nReminder: this zeroes the counter, it does not empty the pad. If the")
        log("pad is saturated, ink will leak from the base. Replace or wash it.")
        return 0

    except Exception as e:
        log(f"\nError: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1
    finally:
        printer.disconnect()


if __name__ == "__main__":
    sys.exit(main())
