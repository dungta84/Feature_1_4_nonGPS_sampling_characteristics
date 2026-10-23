"""Explicit metric scale and clockwise-from-grid-north image orientation adapter.

No GPS, reference search, parameter optimization or descriptor matching occurs.
Query GSD and heading are mandatory externally established inputs, not defaults
inferred from relative altitude or an unverified DJI yaw reference.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from scipy import ndimage

from .georeference import flip_vertical


def positive(value, name):
    if isinstance(value, (bool, np.bool_)) or not np.isscalar(value) or not np.isfinite(value) or value <= 0:
        raise ValueError(f'{name} must be finite and positive')
    return float(value)


def estimate_nadir_gsd(*, height_agl_m, focal_length_mm, sensor_width_mm, image_width_px):
    """GSD=H_AGL*sensor_width/(focal_length*image_width), metres/source pixel.

    Requires the ACTIVE imaged sensor width and actual height above the imaged
    plane. Near-nadir pinhole, square pixels, negligible distortion and flat
    terrain are assumptions. Relative altitude above takeoff, 35mm-equivalent
    focal length and camera model alone do not establish these inputs.
    """
    height = positive(height_agl_m, 'height_agl_m')
    focal = positive(focal_length_mm, 'focal_length_mm')
    sensor = positive(sensor_width_mm, 'sensor_width_mm')
    width = positive(image_width_px, 'image_width_px')
    if width != int(width):
        raise ValueError('image_width_px must be an integer')
    return height*sensor/(focal*width)


@dataclass(frozen=True)
class QueryFrame:
    """Geometry between original query UL edges and a centered north-up crop.

    heading_deg is CLOCKWISE from UTM GRID north to the image's TOP direction.
    The source UL->north-up UL matrix is s*[[cos,-sin],[sin,cos]], s=gq/gref.
    Both image centers map exactly; dimensions are cropped, never stretched.
    The output rectangle has the rotated bounding box's aspect ratio and is
    scaled down to fit inside the source footprint. It isn't claimed to be
    the globally largest-area inscribed rectangle. There are no padded pixels.
    """
    source_size_wh: tuple[int, int]
    source_gsd_m_per_px: float
    target_gsd_m_per_px: float
    heading_deg: float

    def __post_init__(self):
        size = np.asarray(self.source_size_wh)
        if size.shape != (2,) or size.dtype.kind not in 'iu' or (size <= 0).any():
            raise ValueError('Source dimensions must be positive integer width,height')
        positive(self.source_gsd_m_per_px, 'source_gsd')
        positive(self.target_gsd_m_per_px, 'target_gsd')
        if isinstance(self.heading_deg, (bool, np.bool_)) or not np.isscalar(self.heading_deg) or not np.isfinite(self.heading_deg):
            raise ValueError('Heading must be a finite explicit clockwise grid-north angle')
        object.__setattr__(self, 'source_size_wh', tuple(int(v) for v in size))
        if min(self.output_size_wh) < 1:
            raise ValueError('Chosen GSD leaves no output pixels')

    @property
    def scale(self):
        return self.source_gsd_m_per_px/self.target_gsd_m_per_px

    @property
    def linear(self):
        angle = np.deg2rad(float(self.heading_deg) % 360)
        cosine, sine = float(np.cos(angle)), float(np.sin(angle))
        # Exact right angles avoid rounding a 512px footprint down to 511px.
        if abs(cosine) < 1e-14:
            cosine = 0.
        if abs(sine) < 1e-14:
            sine = 0.
        return self.scale*np.array([[cosine, -sine], [sine, cosine]])

    @property
    def output_size_wh(self):
        w, h = self.source_size_wh
        a, b = np.abs(self.linear[0])/self.scale
        desired = self.scale*np.array([a*w+b*h, b*w+a*h])
        fraction = min(self.scale*w/(a*desired[0]+b*desired[1]),
                       self.scale*h/(b*desired[0]+a*desired[1]))
        return tuple(int(math.floor(v+1e-10)) for v in desired*fraction)

    @property
    def offset(self):
        return np.array(self.output_size_wh)/2-self.linear @ (np.array(self.source_size_wh)/2)

    def source_to_prepared_ul(self, points):
        values = np.asarray(points, dtype=np.float64)
        if values.ndim < 1 or values.shape[-1] != 2 or not np.isfinite(values).all():
            raise ValueError('Expected finite (...,2) continuous pixel coordinates')
        return values @ self.linear.T + self.offset

    def prepared_to_source_ul(self, points):
        values = np.asarray(points, dtype=np.float64)
        if values.ndim < 1 or values.shape[-1] != 2 or not np.isfinite(values).all():
            raise ValueError('Expected finite (...,2) continuous pixel coordinates')
        return (values-self.offset) @ np.linalg.inv(self.linear).T

    def source_to_prepared_ll(self, points):
        return flip_vertical(self.source_to_prepared_ul(flip_vertical(points, self.source_size_wh[1])), self.output_size_wh[1])

    def prepared_to_source_ll(self, points):
        return flip_vertical(self.prepared_to_source_ul(flip_vertical(points, self.output_size_wh[1])), self.source_size_wh[1])

    def as_dict(self):
        return dict(source_size_wh=list(self.source_size_wh), output_size_wh=list(self.output_size_wh),
            source_gsd_m_per_px=float(self.source_gsd_m_per_px), target_gsd_m_per_px=float(self.target_gsd_m_per_px),
            source_to_prepared_scale=self.scale, heading_clockwise_from_grid_north_deg=float(self.heading_deg),
            linear=self.linear.tolist(), offset=self.offset.tolist(),
            coordinate_convention='continuous pixel edges; LL=(u,H-v); no added .5',
            cropping='centered inscribed rectangle; rotated-bounding-box aspect; dimensions floored',
            interpolation='bilinear at pixel centers; edge clamp; gaussian antialias sigma=max(0,(1/scale-1)/2)',
            retained_area_fraction=float(np.prod(self.output_size_wh)/(self.scale**2*np.prod(self.source_size_wh))),
            translation_to_utm=None, GPS_used=False)


def prepare_rgb(rgb, frame):
    """Resample a standalone RGB uint8 query into the declared frame.

    Array indices represent pixel centers. The +/-0.5 in the interpolation
    offset converts indices to/from edges; point transforms themselves never
    add .5. Rotation and isotropic scaling happen in one resampling operation.
    """
    if (not isinstance(rgb, np.ndarray) or rgb.dtype != np.uint8 or rgb.ndim != 3
            or rgb.shape[2] != 3 or tuple(rgb.shape[1::-1]) != frame.source_size_wh):
        raise ValueError('RGB uint8 image dimensions disagree with query frame')
    width, height = frame.output_size_wh
    corners = frame.prepared_to_source_ul([[0, 0], [width, 0], [width, height], [0, height]])
    if (corners < -1e-8).any() or (corners > np.array(frame.source_size_wh)+1e-8).any():
        raise ValueError('Prepared crop would include padding outside the source image')
    inverse = np.linalg.inv(frame.linear)
    swap = np.array([[0, 1], [1, 0]])
    index_matrix = swap @ inverse @ swap
    index_offset = swap @ (inverse @ (np.array([.5, .5])-frame.offset)-.5)
    sigma = max(0., (1/frame.scale-1)/2)
    values = rgb.astype(np.float64)
    if sigma:
        values = ndimage.gaussian_filter(values, (sigma, sigma, 0), mode='nearest')
    output = np.empty((height, width, 3), dtype=np.uint8)
    for channel in range(3):
        sampled = ndimage.affine_transform(values[..., channel], index_matrix, index_offset,
            output_shape=(height, width), order=1, mode='nearest', prefilter=False)
        output[..., channel] = np.rint(np.clip(sampled, 0, 255)).astype(np.uint8)
    return output
