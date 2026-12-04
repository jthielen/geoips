# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Utils to handle time stamp information within xarray objects."""

from typing_extensions import deprecated

from geoips import deprecation

from geoips.utils.time import (
    get_posix_from_datetime,
    get_datetime_from_datetime64,
    array_to_time as xarray_to_time,
)  # noqa: F401


@deprecation.deprecate_callable()
@deprecated(
    """
    Component: xarray utilities
    Reference Issue: https://thielen.science/placeholder#TODO-ACCESSOR-CLEANUP
    Replacement: Use xarray_obj.geoips.get_minimum_time() instead
    Deprecated In: 2.0.0
    Removal In: 2.2.0
    """,
    category=None,
)
def get_min_from_xarray_time(xarray_obj, varname):
    """Get the minimum time as a datetime object from xarray object.

    Parameters
    ----------
    xarray_obj : xarray.Dataset or xarray.DataArray
        xarray object from which to extract the minimum time
    varname : str
        Timestamp variable name from which to extract the minimum time

    Returns
    -------
    datetime.datetime
        Python datetime.datetime object representing minimum time of the
        Dataset or DataArray
    """
    return xarray_obj.geoips.get_minimum_time(varname)


@deprecation.deprecate_callable()
@deprecated(
    """
    Component: xarray utilities
    Reference Issue: https://thielen.science/placeholder#TODO-ACCESSOR-CLEANUP
    Replacement: Use xarray_obj.geoips.get_maximum_time() instead
    Deprecated In: 2.0.0
    Removal In: 2.2.0
    """,
    category=None,
)
def get_max_from_xarray_time(xarray_obj, varname):
    """Get the maximum time as a datetime object from xarray object.

    Parameters
    ----------
    xarray_obj : xarray.Dataset or xarray.DataArray
        xarray object from which to extract the maximum time
    varname : str
        Timestamp variable name from which to extract the maximum time

    Returns
    -------
    datetime.datetime
        Python datetime.datetime object representing maximum time of the
        Dataset or DataArray
    """
    return xarray_obj.geoips.get_maximum_time(varname)


@deprecation.deprecate_callable()
@deprecated(
    """
    Component: xarray utilities
    Reference Issue: https://thielen.science/placeholder#TODO-ACCESSOR-CLEANUP
    Replacement: Use inxr.geoips.fix_improper_datetimes() instead
    Deprecated In: 2.0.0
    Removal In: 2.2.0
    """,
    category=None,
)
def fix_datetime(inxr):
    """Masks the input xarray that has improper datetimes (negatives).

    Parameters
    ----------
    inxr : xarray.Dataset
        Input xarray with datetimes in raw float64 value

    Returns
    -------
    xarray.Dataset
        Xarray with times reformatted as datetimes

    Notes
    -----
    Depreciated versions of xarray cast this as a functional NaT value
    """
    return inxr.geoips.fix_improper_datetimes()
