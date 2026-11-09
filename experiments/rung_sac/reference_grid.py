"""Read a north-up WGS 84 RGBA PNG and prepare the Rừng Sác analysis grid."""

from dataclasses import dataclass
from math import cos, radians, sin, sqrt

import numpy as np
from PIL import Image


ANALYSIS_GSD_M = 0.20
# The supplied orthomosaic has 409,789,852 pixels.
MAX_NATIVE_PIXELS = 450_000_000


@dataclass(frozen=True)
class ReferenceGrid:
    native_size_wh: tuple[int, int]
    analysis_size_wh: tuple[int, int]
    northwest_lon_lat: tuple[float, float]
    native_scale_deg: tuple[float, float]
    analysis_spacing_m: tuple[float, float]

    @classmethod
    def from_image(cls, image):
        tags = image.getexif()
        keys = tags.get(34735, ())
        if len(keys) < 4 or len(keys) != 4 + 4 * keys[3]:
            raise ValueError('Missing or invalid PNG GeoKeyDirectory')
        directory = {
            code: (location, count, value)
            for code, location, count, value in zip(keys[4::4], keys[5::4], keys[6::4], keys[7::4])
        }
        expected = {1024: 2, 1025: 1, 2048: 4326}
        if any(directory.get(code) != (0, 1, value) for code, value in expected.items()):
            raise ValueError('Reference must use geographic WGS 84 and RasterPixelIsArea')

        scale = tags.get(33550, ())
        tie = tags.get(33922, ())
        if (len(scale) != 3 or len(tie) != 6 or 34264 in tags
                or not np.isfinite([*scale, *tie]).all()
                or scale[0] <= 0 or scale[1] <= 0 or tuple(tie[:2]) != (0, 0)):
            raise ValueError('Reference requires positive pixel scales and a north-west tie point')

        w, h = image.size
        lon, lat = tie[3:5]
        sx, sy = scale[:2]
        if not (-180 <= lon < lon + w * sx <= 180 and -90 <= lat - h * sy < lat <= 90):
            raise ValueError('Invalid WGS 84 bounds')

        # Local WGS 84 metric scale at the raster's mid-latitude.
        mid_lat = radians(lat - h * sy / 2)
        inverse_flattening = 298.257223563
        eccentricity_squared = (2 - 1 / inverse_flattening) / inverse_flattening
        d = sqrt(1 - eccentricity_squared * sin(mid_lat) ** 2)
        metres_per_radian = 6378137
        width_m = w * radians(sx) * metres_per_radian * cos(mid_lat) / d
        height_m = h * radians(sy) * metres_per_radian * (1 - eccentricity_squared) / d ** 3
        out_w = max(1, round(width_m / ANALYSIS_GSD_M))
        out_h = max(1, round(height_m / ANALYSIS_GSD_M))
        return cls(image.size, (out_w, out_h), (lon, lat), (sx, sy),
                   (width_m / out_w, height_m / out_h))

    def analysis_to_native(self, centers):
        """Convert continuous lower-left analysis pixels to upper-left native pixels."""
        upper_left = np.array(centers, dtype=float, copy=True)
        upper_left[..., 1] = self.analysis_size_wh[1] - upper_left[..., 1]
        return upper_left * (np.asarray(self.native_size_wh) / self.analysis_size_wh)

    def native_to_lon_lat(self, pixels):
        return self.northwest_lon_lat + pixels * np.array([self.native_scale_deg[0], -self.native_scale_deg[1]])

    def lon_lat_to_native(self, lon_lat):
        return (lon_lat - self.northwest_lon_lat) / np.array([self.native_scale_deg[0], -self.native_scale_deg[1]])


def read_reference(path):
    previous_limit = Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS = MAX_NATIVE_PIXELS
        with Image.open(path) as image:
            if image.format != 'PNG' or image.mode != 'RGBA':
                raise ValueError('Reference must be an RGBA PNG with an alpha validity mask')
            if image.width * image.height > MAX_NATIVE_PIXELS:
                raise ValueError('Reference exceeds the supported native pixel count')
            grid = ReferenceGrid.from_image(image)
            if np.prod(grid.analysis_size_wh, dtype=object) > MAX_NATIVE_PIXELS:
                raise ValueError('Reference exceeds the supported analysis pixel count')
            reduced = image.resize(grid.analysis_size_wh, Image.Resampling.BOX)
    finally:
        Image.MAX_IMAGE_PIXELS = previous_limit

    rgb = np.array(reduced.convert('RGB'))
    valid = np.asarray(reduced.getchannel('A')) == 255
    # Use neutral RGB outside the usable mosaic for the shared Lab/Otsu call.
    rgb[~valid] = 255
    return grid, rgb, valid
