"""
Epson USB Printer — device discovery and waste ink counter access over USB.

The reset works by writing the model's waste counter addresses in the printer's
EEPROM, using Epson factory commands carried over IEEE 1284.4 (see d4.py).

There is no button combination that resets the waste counter on these printers.
The button trick that circulates online is the ink charge / ink level reset,
which does not touch the waste counter.
"""

import usb.core
import usb.util
import usb.backend.libusb1

from .d4 import D4Link, WriteRejected
from .models import find_spec

EPSON_VENDOR_ID = 0x04B8

USB_CLASS_PRINTER = 0x07
USB_CLASS_VENDOR = 0xFF

LIBUSB_PATHS = [
    "/usr/local/lib/libusb-1.0.dylib",
    "/opt/homebrew/lib/libusb-1.0.dylib",
]


def _get_backend():
    for path in LIBUSB_PATHS:
        try:
            backend = usb.backend.libusb1.get_backend(find_library=lambda x, p=path: p)
            if backend:
                return backend
        except Exception:
            continue
    return usb.backend.libusb1.get_backend()


def _read_string(dev, index):
    try:
        return usb.util.get_string(dev, index)
    except Exception:
        return None


def _find_printer_interface(dev):
    """Pick a bulk in/out pair, preferring the printer-class interface.

    The old code took cfg[(0,0)] blindly, which lands on a scanner or a
    vendor-specific interface on multifunction devices.
    """
    try:
        cfg = dev.get_active_configuration()
    except usb.core.USBError:
        dev.set_configuration()
        cfg = dev.get_active_configuration()

    fallback = None
    for intf in cfg:
        if intf.bAlternateSetting != 0:
            continue
        if intf.bInterfaceClass not in (USB_CLASS_PRINTER, USB_CLASS_VENDOR):
            continue

        ep_out = usb.util.find_descriptor(
            intf,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT
            and usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK,
        )
        ep_in = usb.util.find_descriptor(
            intf,
            custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN
            and usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK,
        )
        if ep_out is None or ep_in is None:
            continue

        if intf.bInterfaceClass == USB_CLASS_PRINTER:
            return intf, ep_out, ep_in
        if fallback is None:
            fallback = (intf, ep_out, ep_in)

    return fallback if fallback else (None, None, None)


def list_epson_usb_printers():
    """Returns all connected Epson USB devices with identification info."""
    backend = _get_backend()
    try:
        devices = list(usb.core.find(find_all=True, idVendor=EPSON_VENDOR_ID, backend=backend))
    except Exception:
        devices = []

    result = []
    for dev in devices:
        product_str = _read_string(dev, dev.iProduct) if dev.iProduct else None
        model, _spec = find_spec(product_str)

        result.append({
            "product_id": f"0x{dev.idProduct:04x}",
            "model": model or product_str or f"Epson (PID: 0x{dev.idProduct:04x})",
            "product_str": product_str or "",
            "supported": model is not None,
        })
    return result


class EpsonUSBPrinter:
    def __init__(self, product_id_hex=None, verbose=False, log=None):
        self.product_id_hex = product_id_hex
        self.device = None
        self.intf = None
        self.link = None
        self.model = None
        self.spec = None
        self.product_str = ""
        self.verbose = verbose
        self.log = log or (lambda msg: None)
        self._detached_interface = None

    def connect(self):
        backend = _get_backend()
        try:
            if self.product_id_hex:
                pid = int(self.product_id_hex, 16)
                self.device = usb.core.find(idVendor=EPSON_VENDOR_ID, idProduct=pid, backend=backend)
            else:
                self.device = usb.core.find(idVendor=EPSON_VENDOR_ID, backend=backend)

            if self.device is None:
                return False, "Printer not found. Check the cable and that it is powered on."

            # NOTE: no device.reset() and no unconditional set_configuration()
            # here. On macOS both steal/tear down an already configured device
            # and the session dies before the first packet goes out.
            self.product_str = _read_string(self.device, self.device.iProduct) or ""
            self.model, self.spec = find_spec(self.product_str)

            intf, ep_out, ep_in = _find_printer_interface(self.device)
            if intf is None:
                return False, "No printer interface with bulk endpoints found on this device."
            self.intf = intf

            # macOS's libusb backend has no kernel driver concept — it raises
            # NotImplementedError instead of returning False.
            try:
                if self.device.is_kernel_driver_active(intf.bInterfaceNumber):
                    self.device.detach_kernel_driver(intf.bInterfaceNumber)
                    self._detached_interface = intf.bInterfaceNumber
            except NotImplementedError:
                pass
            except usb.core.USBError:
                pass

            usb.util.claim_interface(self.device, intf.bInterfaceNumber)

            self.link = D4Link(ep_out, ep_in, verbose=self.verbose, log=self.log)

            label = self.model or self.product_str or f"PID 0x{self.device.idProduct:04x}"
            return True, f"Connected: {label}"

        except usb.core.USBError as e:
            msg = str(e)
            if "Access denied" in msg or "Operation not permitted" in msg:
                return False, "Permission denied. Try running with sudo."
            if "Resource busy" in msg or "busy" in msg.lower():
                return False, (
                    "USB interface busy — CUPS is holding the printer. "
                    "Run: cancel -a -x && sudo launchctl stop org.cups.cupsd"
                )
            return False, f"USB error: {msg}"
        except Exception as e:
            return False, f"Connection error: {str(e)}"

    def _require_spec(self, spec=None):
        spec = spec or self.spec
        if spec is None:
            raise ValueError(
                f"Unrecognised model ({self.product_str or 'no descriptor'}). "
                "Pass the model explicitly with --model."
            )
        return spec

    def read_waste_counters(self, spec=None):
        """Read every waste counter address. Returns a list of pad dicts."""
        spec = self._require_spec(spec)
        results = []
        with self.link as link:
            for pad in spec["pads"]:
                values = [(addr, link.read_eeprom(spec["rkey"], addr)) for addr in pad["addr"]]
                results.append({"desc": pad["desc"], "values": values})
        return results

    def reset_waste_counters(self, spec=None):
        """Write the reset values and read each address back to confirm.

        Returns (ok, written, total, details).
        """
        spec = self._require_spec(spec)
        details = []
        written = 0
        total = 0

        with self.link as link:
            for pad in spec["pads"]:
                for addr, value in zip(pad["addr"], pad["reset"]):
                    total += 1
                    try:
                        ok, readback = link.write_and_verify(
                            spec["rkey"], addr, value, spec["wkey"]
                        )
                    except WriteRejected as e:
                        details.append({
                            "pad": pad["desc"], "addr": addr, "expected": value,
                            "readback": None, "ok": False, "error": str(e),
                        })
                        return False, written, total, details
                    if ok:
                        written += 1
                    details.append({
                        "pad": pad["desc"], "addr": addr, "expected": value,
                        "readback": readback, "ok": ok, "error": None,
                    })

        return written == total, written, total, details

    def disconnect(self):
        if self.device:
            try:
                if self.intf is not None:
                    usb.util.release_interface(self.device, self.intf.bInterfaceNumber)
                if self._detached_interface is not None:
                    self.device.attach_kernel_driver(self._detached_interface)
            except Exception:
                pass
            try:
                usb.util.dispose_resources(self.device)
            except Exception:
                pass
        self.device = None
        self.link = None
