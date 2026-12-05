"""Offline checks for synthetic building permit files."""
from __future__ import annotations
import sys

# Python 3.11 limits decimal conversions by default; input sizes are unrestricted.
if hasattr(sys, 'set_int_max_str_digits'):
    sys.set_int_max_str_digits(0)
