"""
Epson Ink Pad Resetter
Free and open-source tool to reset waste ink counters on Epson printers

Version: 2.0.0
License: GPL v3
Original author: jmbento
Maintainer of this fork: jxnata
"""

from .usb_printer import EpsonUSBPrinter, list_epson_usb_printers
from .models import PRINTER_SPECS, find_spec

__version__ = "2.0.0"
__all__ = ["EpsonUSBPrinter", "list_epson_usb_printers", "PRINTER_SPECS", "find_spec"]
