# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Pre-defined annotation shortcuts, for consistency in type-based registries."""

import numpy as np
import xarray as xr

NdarrayList = list[np.ndarray]
DatasetDict = dict[str, xr.Dataset]
