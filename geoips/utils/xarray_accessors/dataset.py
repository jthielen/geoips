# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""GeoIPS's xarray Dataset accessor."""

from itertools import starmap, repeat

import numpy as np
import xarray as xr
from xarray.core.types import T_DuckArray

from geoips.utils.xarray_accessors._shared import (
    GeoipsAccessor,
    DatetimeMixin,
    _GEOIPS_COORD_NAMES,
)
from geoips.utils.time import array_to_time


@xr.register_dataset_accessor("geoips")
class GeoipsDatasetAccessor(GeoipsAccessor, DatetimeMixin):
    """GeoIPS Accessor for Datasets."""

    def __init__(self, ds):
        """Create accessor."""
        super().__init__(ds)

    @property
    def as_array_list(self) -> list[T_DuckArray | np.typing.ArrayLike]:
        """Return dataset data vars as list of array contents, directly.

        Contrast with ds.geoips.as_ndarray_list, which casts to ndarrays and filters
        out any data variables named "latitude" or "longitude".
        """
        return [a.data for a in dict(self._data.data_vars).values()]

    @property
    def as_ndarray_list(self) -> list[np.ndarray]:
        """Return dataset data vars, cast to ndarray and filtered, as a list.

        Contrast with ds.geoips.as_array_list, which returns the direct array contents.
        """
        list_arrays = []
        for var in self._data.data_vars:
            if var not in ["latitude", "longitude"]:
                list_arrays.append(self._data[var].values)

        return list_arrays

    def fix_improper_datetimes(self, time_coord: str = "time") -> xr.Dataset:
        """Mask this Dataset having improper datetimes (negatives).

        Parameters
        ----------
        time_coord: str, optional
            Variable name of the time coordinate. Defaults to "time".

        Returns
        -------
        xarray.Dataset
            Dataset with times reformatted as datetimes

        Notes
        -----
        An earlier version of this helper noted that old versions of xarray would cast
        this as a functional NaT value.
        """
        tmp_mask = np.where(
            self._data[time_coord].values < 0,
            np.nan,
            self._data[time_coord].time.values,
        )
        if (
            "units" in self._data[time_coord].attrs
            and "since" in self._data[time_coord].attrs["units"]
        ):
            refactor_date = list(
                starmap(
                    array_to_time,
                    zip(
                        tmp_mask,
                        np.isnan(tmp_mask),
                        repeat(self._data[time_coord].attrs["units"]),
                    ),
                )
            )
        else:
            refactor_date = list(
                starmap(array_to_time, zip(tmp_mask, np.isnan(tmp_mask)))
            )
        self._data[time_coord].values = np.asarray(refactor_date)

        return self._data

    def normalize_standard_coords(self) -> xr.Dataset:
        """Ensure standard GeoIPS coordinate variables are set as coords.

        GeoIPS readers and legacy plugins commonly expose geolocation variables as
        regular xarray data variables. For OBP routing and type conversion, latitude
        and longitude should remain available through normal xarray access patterns
        while not being mistaken for science/product data variables.

        Returns
        -------
        xarray.Dataset
            The normalized Dataset, or the original Dataset if it has no standard
            GeoIPS coordinate variables in ``data_vars``.
        """
        coord_names = {
            name for name in _GEOIPS_COORD_NAMES if name in self._data.data_vars
        }
        if not coord_names:
            return self._data
        return self._data.set_coords(coord_names)

    @property
    def as_single_var_dataset_dict(self) -> dict[str, xr.Dataset]:
        """Split this multi-variable Dataset into dict of single-variable datasets.

        Keys are the data-variable names; each value is a ``Dataset`` containing
        exactly one data variable (plus shared coordinates).
        """
        dataset = self.normalize_standard_coords()
        result: dict[str, xr.Dataset] = {}
        for var in dataset.data_vars:
            result[var] = dataset[[var]].geoips.normalize_standard_coords()
        return result
