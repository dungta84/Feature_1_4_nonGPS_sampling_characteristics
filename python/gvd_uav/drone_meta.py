"""Read drone operating parameters from a DJI JPEG (EXIF + XMP).

XMP tags (namespace drone-dji, see ExifTool "DJI Tags"): RelativeAltitude
(metres above the TAKE-OFF point, not above the canopy), AbsoluteAltitude,
GimbalYawDegree, GimbalPitchDegree, GimbalRollDegree, FlightYawDegree.
EXIF: FocalLength (mm).  The sensor width is not stored reliably and must be
given for the camera model.
"""
from __future__ import annotations

import re
from typing import Dict, Optional

from PIL import Image

_XMP_TAGS = ("RelativeAltitude", "AbsoluteAltitude", "GimbalYawDegree", "GimbalPitchDegree",
             "GimbalRollDegree", "FlightYawDegree", "FlightPitchDegree", "FlightRollDegree")


def read_dji_metadata(path: str) -> Dict[str, Optional[float]]:
    out: Dict[str, Optional[float]] = {k: None for k in _XMP_TAGS}
    out["FocalLength_mm"] = None
    raw = open(path, "rb").read()
    a, b = raw.find(b"<x:xmpmeta"), raw.find(b"</x:xmpmeta")
    if a >= 0 and b > a:
        xmp = raw[a:b].decode("utf-8", "ignore")
        for k in _XMP_TAGS:
            m = re.search(rf'drone-dji:{k}\s*=\s*"([^"]+)"', xmp) or \
                re.search(rf"<drone-dji:{k}>([^<]+)</drone-dji:{k}>", xmp)
            if m:
                try:
                    out[k] = float(m.group(1))
                except ValueError:
                    pass
    try:
        exif = Image.open(path).getexif()
        fl = exif.get_ifd(0x8769).get(0x920A)      # ExifIFD FocalLength
        if fl is not None:
            out["FocalLength_mm"] = float(fl)
    except Exception:
        pass
    return out
