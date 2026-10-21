"""Float64 affine conversions for already georeferenced EPSG:32648 images.

Upper-left coordinates are continuous pixel-edge (u, v), +u right, +v down.
Feature 4 coordinates are continuous lower-left (x, y), +x right, +y up.
Pixel [row, col] has centers (col+.5, row+.5) and (col+.5, H-row-.5).
These APIs accept coordinates, not array indices: they never add .5, round,
clip, resize, rotate an image, or estimate a geographic position from RGB.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

import numpy as np
from numpy.typing import ArrayLike, NDArray

Coordinates: TypeAlias = NDArray[np.float64]  # shape (..., 2), including (2,)
AffineCoefficients: TypeAlias = tuple[float, float, float, float, float, float]


def _coordinates(points: ArrayLike) -> Coordinates:
    values = np.asarray(points)
    if (values.ndim < 1 or values.shape[-1] != 2
            or values.dtype.kind not in 'fiu'):
        raise ValueError('Coordinates must be real numeric arrays of shape (..., 2)')
    values = np.asarray(values, dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError('Coordinates must be finite')
    return values


def flip_vertical(points: ArrayLike, image_height: float) -> Coordinates:
    """Convert UL (u,v) <-> LL (x,y) as (x, H-y), without a half-pixel shift.

    The operation is its own inverse. Accepts a point, an Nx2 candidate array,
    or any batch with last dimension two. Boundaries and out-of-image points
    are allowed; transforming an estimate never silently clips it to a crop.
    """
    height = np.asarray(image_height)
    if (height.ndim != 0 or height.dtype.kind not in 'fiu'
            or not np.isfinite(height) or height <= 0):
        raise ValueError('Image height must be a finite positive real scalar')
    result = _coordinates(points).copy()
    result[..., 1] = float(height) - result[..., 1]
    if not np.isfinite(result).all():
        raise ValueError('Coordinate conversion overflowed float64')
    return result


@dataclass(frozen=True)
class PixelUTMTransform:
    """Invertible pixel-edge -> EPSG:32648 affine, in metres.

    Coefficients use Affine/Rasterio order (a,b,c,d,e,f), NOT GDAL geotransform
    order: E=a*u+b*v+c, N=d*u+e*v+f. Rotation, shear and unequal axis scales
    are supported. This is an affine in UTM; it does not reproject lon/lat.
    All methods preserve shape (...,2) and return new float64 arrays.
    """

    affine: AffineCoefficients

    def __post_init__(self) -> None:
        raw = np.asarray(self.affine)
        if raw.shape != (6,) or raw.dtype.kind not in 'fiu':
            raise ValueError('Affine must contain six real numeric coefficients')
        values = np.asarray(raw, dtype=np.float64)
        if not np.isfinite(values).all():
            raise ValueError('Affine coefficients must be finite')
        linear = values[[0, 1, 3, 4]].reshape(2, 2)
        try:
            inverse = np.linalg.inv(linear)
        except np.linalg.LinAlgError as exc:
            raise ValueError('Affine linear part must be invertible') from exc
        if (not np.isfinite(inverse).all()
                or np.linalg.cond(linear) * np.finfo(np.float64).eps >= 1):
            raise ValueError('Affine is numerically singular in float64')
        object.__setattr__(self, 'affine', tuple(float(v) for v in values))

    @property
    def _linear(self) -> Coordinates:
        a, b, _, d, e, _ = self.affine
        return np.array([[a, b], [d, e]], dtype=np.float64)

    @property
    def _offset(self) -> Coordinates:
        return np.array([self.affine[2], self.affine[5]], dtype=np.float64)

    @property
    def inverse_affine(self) -> AffineCoefficients:
        """(a,b,c,d,e,f) mapping UTM (E,N) to upper-left (u,v)."""
        linear = np.linalg.inv(self._linear)
        offset = -linear @ self._offset
        return (float(linear[0, 0]), float(linear[0, 1]), float(offset[0]),
                float(linear[1, 0]), float(linear[1, 1]), float(offset[1]))

    def upper_left_to_utm(self, points: ArrayLike) -> Coordinates:
        """Continuous UL (u,v) -> UTM (E,N); no bounds check or .5 shift."""
        with np.errstate(over='raise', invalid='raise'):
            return _coordinates(points) @ self._linear.T + self._offset

    def utm_to_upper_left(self, points: ArrayLike) -> Coordinates:
        """UTM (E,N) -> continuous UL (u,v), without rounding to pixel indices.

        Subtract the map origin first to avoid unnecessary cancellation from
        directly applying the large intercept of the inverse affine.
        """
        with np.errstate(over='raise', invalid='raise'):
            return (_coordinates(points) - self._offset) @ np.linalg.inv(self._linear).T

    def lower_left_to_utm(self, points: ArrayLike, *, image_height: float) -> Coordinates:
        """Feature 4 LL (x,y) -> UTM, using UL=(x,H-y)."""
        return self.upper_left_to_utm(flip_vertical(points, image_height))

    def utm_to_lower_left(self, points: ArrayLike, *, image_height: float) -> Coordinates:
        """UTM -> Feature 4 LL (x,y), using y=H-v."""
        return flip_vertical(self.utm_to_upper_left(points), image_height)
